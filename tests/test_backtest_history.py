import httpx

from faultline.evaluation.history import RESERVE, seconds_to_wait, todo


def headers(remaining: int, reset: int) -> httpx.Headers:
    return httpx.Headers({"x-ratelimit-remaining": str(remaining), "x-ratelimit-reset": str(reset)})


def test_no_wait_while_the_allowance_is_above_the_reserve():
    assert seconds_to_wait(headers(RESERVE + 1, 2000), now=1000) == 0


def test_waits_until_the_reset_at_the_reserve():
    assert seconds_to_wait(headers(RESERVE, 1600), now=1000) == 615


def test_no_wait_without_headers():
    assert seconds_to_wait(httpx.Headers(), now=1000) == 0


def test_todo_skips_done_and_repeatedly_failing_repositories():
    state = {"done": ["a/a"], "failed": {"b/b": 3, "c/c": 1}}
    assert todo(["a/a", "b/b", "c/c", "d/d"], state) == ["c/c", "d/d"]
