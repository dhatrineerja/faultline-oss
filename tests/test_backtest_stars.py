import pytest

from faultline.evaluation.stars import parse


def test_counts_and_deleted_repositories():
    body = {
        "data": {"r0": {"stargazerCount": 42}, "r1": None},
        "errors": [{"type": "NOT_FOUND"}],
    }
    assert parse(["a/a", "b/b"], body) == {"a/a": 42, "b/b": None}


def test_any_other_error_is_not_recorded_as_a_missing_repository():
    with pytest.raises(RuntimeError):
        parse(["a/a"], {"data": {"r0": None}, "errors": [{"type": "RATE_LIMITED"}]})
