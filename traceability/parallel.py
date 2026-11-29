"""Run per-component work on a few threads and keep the results in input order."""

import threading

from traceability.budget import CapReached

LOG_LOCK = threading.Lock()


def ordered_map(work, items, workers=1, stop=None):
    """Yield work(item) for each item that was started, in input order.

    The first item runs alone, so the calls that follow can reuse the prompt cache it wrote. `stop` is
    asked, under one lock, each time a worker is about to take the next item. Once it answers true no
    further item starts, so the items that started are exactly the first N.

    `work` may also raise CapReached when a spending limit stops it part-way. That item has no result.
    No further item starts, the results before it are yielded, and the generator returns without an
    error. Items in flight after it finish, so their spend is recorded, and their results are dropped,
    so what is yielded is always an unbroken run of the first items.

    When `work` raises, no further item starts. Results before the failed item are yielded and then the
    error is raised. Items that were in flight after it finish, so their spend is recorded, and their
    results are dropped. The generator returns only after every worker has finished.
    """
    items = list(items)
    stop = stop or (lambda: False)
    if workers <= 1 or len(items) < 3:
        for item in items:
            if stop():
                return
            try:
                result = work(item)
            except CapReached:
                return
            yield result
        return
    if stop():
        return
    try:
        first = work(items[0])
    except CapReached:
        return
    yield first

    lock = threading.Lock()
    changed = threading.Condition(lock)
    results, state = {}, {"next": 1, "halt": False}

    def run():
        while True:
            with lock:
                # Taking the next item and asking stop() are one step, so no later item can start before an earlier one.
                if state["halt"] or state["next"] >= len(items) or stop():
                    state["halt"] = True
                    changed.notify_all()
                    return
                index = state["next"]
                state["next"] += 1
            try:
                outcome = (True, work(items[index]))
            except BaseException as error:  # handed to the consumer, in order
                outcome = (False, error)
            with lock:
                results[index] = outcome
                if not outcome[0]:
                    state["halt"] = True
                changed.notify_all()

    threads = [threading.Thread(target=run, daemon=True) for _ in range(min(workers, len(items) - 1))]
    for thread in threads:
        thread.start()
    try:
        for index in range(1, len(items)):
            with lock:
                while index not in results and not (state["halt"] and index >= state["next"]):
                    changed.wait()
                if index not in results:
                    return
                done, value = results.pop(index)
            if not done:
                if isinstance(value, CapReached):
                    return
                raise value
            yield value
    finally:
        with lock:
            state["halt"] = True
        for thread in threads:
            thread.join()
