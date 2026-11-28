"""Run per-component work on a few threads and keep the results in input order."""

import threading
from concurrent.futures import ThreadPoolExecutor

LOG_LOCK = threading.Lock()


def ordered_map(work, items, workers=1):
    """Yield work(item) for each item, in input order.

    The first item runs alone, so the calls that follow can reuse the prompt cache it wrote. When the
    consumer stops reading (a spending cap, an error), items that have not started are skipped; items
    already running finish, so a cap can be passed by at most workers - 1 components.
    """
    items = list(items)
    if workers <= 1 or len(items) < 3:
        for item in items:
            yield work(item)
        return
    cancelled, skipped = threading.Event(), object()

    def guarded(item):
        return skipped if cancelled.is_set() else work(item)

    try:
        yield work(items[0])
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for result in pool.map(guarded, items[1:]):
                if result is skipped:
                    return
                yield result
    finally:
        cancelled.set()
