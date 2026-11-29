import threading
import time

import pytest

from traceability.parallel import ordered_map


def test_results_keep_input_order_whatever_finishes_first():
    def work(item):
        time.sleep(0.02 * (5 - item))
        return item * 10

    assert list(ordered_map(work, range(5), workers=4)) == [0, 10, 20, 30, 40]
    assert list(ordered_map(work, range(5), workers=1)) == [0, 10, 20, 30, 40]


def test_first_item_finishes_before_any_other_starts():
    events, lock = [], threading.Lock()

    def work(item):
        with lock:
            events.append(("start", item))
        time.sleep(0.02)
        with lock:
            events.append(("end", item))
        return item

    list(ordered_map(work, range(6), workers=3))
    assert events[:2] == [("start", 0), ("end", 0)]


def test_items_not_started_are_skipped_once_the_consumer_stops():
    started, lock = [], threading.Lock()

    def work(item):
        with lock:
            started.append(item)
        time.sleep(0.05)
        return item

    results = ordered_map(work, range(40), workers=2)
    taken = [next(results), next(results)]
    results.close()
    assert taken == [0, 1]
    assert len(started) <= 6


def test_an_error_in_one_item_reaches_the_consumer():
    def work(item):
        if item == 2:
            raise ValueError("boom")
        return item

    results = ordered_map(work, range(5), workers=2)
    assert [next(results), next(results)] == [0, 1]
    with pytest.raises(ValueError, match="boom"):
        next(results)


def test_tests_cannot_reach_an_outside_host():
    import socket

    import pytest

    with pytest.raises(RuntimeError, match="Tests run offline"):
        socket.create_connection(("192.0.2.1", 443), timeout=1)
