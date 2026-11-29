"""Run per-component work on a few threads and keep the results in input order."""

import threading
from concurrent.futures import ThreadPoolExecutor

LOG_LOCK = threading.Lock()


def ordered_map(work, items, workers=1, stop=None):
    """Yield work(item) for each item that was started, in input order.

    The first item runs alone, so the calls that follow can reuse the prompt cache it wrote. `stop` is
    asked before each item starts. Once it answers true, no further item starts; items already running
    finish and are still yielded, so nothing that was paid for is dropped. For a spending cap this means
    `work` must record its own spend as it goes, and the cap can then be passed by at most the `workers`
    components in flight when it was reached. When `work` raises, results before that item are yielded,
    then the error is raised, and no further item starts.
    """
    items = list(items)
    stop = stop or (lambda: False)
    if workers <= 1 or len(items) < 3:
        for item in items:
            if stop():
                return
            yield work(item)
        return
    cancelled, skipped = threading.Event(), object()

    def guarded(item):
        # Workers take items in input order, and stop() stays true once true, so the skipped items are a suffix.
        return skipped if cancelled.is_set() or stop() else work(item)

    try:
        if stop():
            return
        yield work(items[0])
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for result in pool.map(guarded, items[1:]):
                if result is skipped:
                    return
                yield result
    finally:
        cancelled.set()
