from datetime import date

from faultline import record
from faultline.evaluation import fresh, v2


def test_the_most_recent_gets_100_and_the_oldest_0_and_ties_share():
    ranks = v2.recency_rank({"a": 1, "b": 10, "c": 10, "d": 400, "e": None})
    assert ranks == {"a": 100, "b": 100 / 3, "c": 100 / 3, "d": 0, "e": None}


def test_a_missing_part_is_left_out_and_not_counted_as_zero():
    assert v2.average({"x": 40, "y": None}, ("x", "y")) == 40
    assert v2.average({"x": None, "y": None}, ("x", "y")) is None


def test_v2_ranks_commits_by_repository_and_releases_by_package():
    rows = [
        {"package": "a", "repo": "o/one", "commit_days": 5, "release_recency_days": 10},
        {"package": "b", "repo": "o/one", "commit_days": 5, "release_recency_days": 900},
        {"package": "c", "repo": "o/two", "commit_days": 500, "release_recency_days": 100},
    ]
    assert record.score_v2(rows) == {"a": 100, "b": 50, "c": 25}


def test_unseen_packages_share_no_name_and_no_repository_with_the_backtest():
    then = {"new": "o/new", "used": "o/x", "sibling": "o/used-repo"}
    later = {"moved": "o/moved"}
    names = ["used", "new", "sibling", "moved", "unmapped"]
    assert fresh.pick(names, then, later, {"used"}, {"o/used-repo"}) == [
        (2, "new", "o/new", "at_cutoff"),
        (4, "moved", "o/moved", "later"),
    ]


def test_the_test_dates_are_the_four_the_formula_was_not_chosen_on():
    assert date(2025, 1, 1) == fresh.REPORT[0] and len(fresh.REPORT) == 4
    assert not set(fresh.REPORT) & set(v2.TUNE)
