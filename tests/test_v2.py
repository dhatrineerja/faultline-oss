from datetime import date

from faultline import record
from faultline.evaluation import fresh, fresh_test, v2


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


def test_the_last_commit_ignores_bots_and_anything_from_the_test_date_on():
    def node(day, login):
        return {"committedDate": f"{day}T10:00:00Z", "author": {"user": {"login": login}}}

    nodes = [node("2025-01-01", "ana"), node("2024-12-30", "dependabot"), node("2024-11-02", "bo")]
    robots = {"dependabot"}
    assert fresh_test.newest_by_person(nodes, robots, date(2025, 1, 1)) == "2024-11-02"
    assert fresh_test.newest_by_person(nodes[:2], robots, date(2025, 1, 1)) is None


def test_the_release_age_ignores_yanked_and_later_releases():
    history = [["1", "2024-01-01T00:00:00", False], ["2", "2024-06-01T00:00:00", True]]
    history.append(["3", "2025-01-01T00:00:00", False])
    assert fresh_test.release_age(history, date(2025, 1, 1)) == 366


def test_a_random_list_is_right_as_often_as_packages_are_abandoned():
    rows = [
        {"package": str(i), "repo": f"o/{i}", "abandoned": i < 10, "v2": i, "commit_days": 5}
        | {"release_recency_days": 5}
        for i in range(100)
    ]
    data = {date(2025, 1, 1): rows}
    result = fresh_test.report(data, fresh_test.SIGNALS, resamples=50)
    assert result["signals"]["Random list"]["precision"] == 0.1
    assert result["signals"][fresh_test.V2]["precision"] == 1  # the lowest scores were abandoned
    assert result["intervals"]["v2_minus"]["Random list"][0] > 0
    assert result["scoring_60_or_more"]["v2"]["abandoned"] == 0
