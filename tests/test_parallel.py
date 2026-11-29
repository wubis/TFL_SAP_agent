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


def test_a_stop_check_ends_the_run_without_dropping_work_that_was_paid_for():
    """A slow early item must not hide spend: every item that started is yielded, and none starts after the limit."""
    spent, started, lock = [0], [], threading.Lock()

    def work(item):
        with lock:
            started.append(item)
        time.sleep(0.2 if item == 1 else 0.01)  # the second item is the slow one
        with lock:
            spent[0] += 1  # the work records its own spend as it finishes
        return item

    results = list(ordered_map(work, range(40), workers=4, stop=lambda: spent[0] >= 3))
    assert results == sorted(started) == list(range(len(results)))  # a prefix, in order, nothing dropped
    assert spent[0] == len(results) <= 3 + 4  # the limit, plus at most the four in flight when it was reached
    assert list(ordered_map(work, range(3), workers=1, stop=lambda: True)) == []
    assert list(ordered_map(work, range(9), workers=3, stop=lambda: True)) == []


def test_an_error_in_one_item_reaches_the_consumer():
    def work(item):
        if item == 2:
            raise ValueError("boom")
        return item

    results = ordered_map(work, range(5), workers=2)
    assert [next(results), next(results)] == [0, 1]
    with pytest.raises(ValueError, match="boom"):
        next(results)


def test_an_error_stops_new_items_even_while_an_earlier_item_is_still_running():
    started, lock = [], threading.Lock()

    def work(item):
        with lock:
            started.append(item)
        if item == 1:
            time.sleep(0.3)  # slow, so the consumer is still waiting on it when item 2 fails
        if item == 2:
            raise ValueError("boom")
        time.sleep(0.01)
        return item

    results = ordered_map(work, range(40), workers=4)
    assert [next(results), next(results)] == [0, 1]
    with pytest.raises(ValueError, match="boom"):
        next(results)
    assert len(started) <= 2 + 4 + 1  # the first two, the failure, and at most the workers in flight when it failed


def test_the_items_that_ran_are_always_the_first_n_however_fast_the_work_is():
    for _ in range(300):
        spent, started, lock = [0], [], threading.Lock()

        def work(item):
            with lock:
                started.append(item)
                spent[0] += 1
            return item

        results = list(ordered_map(work, range(30), workers=6, stop=lambda: spent[0] >= 8))
        assert results == sorted(started) == list(range(len(results)))


def test_tests_cannot_reach_an_outside_host(monkeypatch):
    import os
    import socket

    with pytest.raises(RuntimeError, match="Tests run offline"):
        socket.create_connection(("192.0.2.1", 443), timeout=1)
    with pytest.raises(RuntimeError, match="Tests run offline"):
        socket.socket().connect_ex(("192.0.2.1", 443))
    assert not any(os.environ.get(name) for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY"))
