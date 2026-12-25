import json
from datetime import date

import pytest

from faultline import record
from faultline.evaluation.compare import NEVER

DAY = date(2027, 1, 1)
WEIGHTS = json.loads(record.TUNED.read_text(encoding="utf-8"))


def _row(name, score, commit_days, **extra):
    parts = dict.fromkeys(
        ["maintainer_activity", "contributor_retention", "responsiveness", "pr_flow"], score
    )
    return {
        "package": name,
        "repo": f"o/{name}",
        "score": score,
        **{f"pct_{k}": v for k, v in parts.items()},
        "pct_release_recency": score,
        "pct_bus_factor": score,
        "graph_terms_included": False,
        "dependency_risk": None,
        "open_advisories": 0,
        "release_recency_days": commit_days,
        "commit_days": commit_days,
        "stars": 10,
        "is_archived": False,
        "is_inactive": False,
        **extra,
    }


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(record, "FOLDER", tmp_path)
    monkeypatch.setattr(record, "MIN_PACKAGES", 1)
    rows = [_row("busy", 90, 1), _row("quiet", 10, 300), _row("unscored", None, 50)]
    rows.append(_row("gone", 5, 900))
    monkeypatch.setattr(record, "load_today", lambda db, lake, today: (rows, DAY))
    return tmp_path


def test_only_packages_that_are_still_going_are_on_a_list():
    assert record.still_going(_row("a", 50, 365))
    assert not record.still_going(_row("a", 50, 366))
    assert not record.still_going(_row("a", 50, 1, is_archived=True))
    assert not record.still_going(_row("a", 50, 1, is_inactive=True))
    assert not record.still_going(_row("a", 50, None))


def test_equal_values_share_a_position():
    assert record.positions([5, 1, 5]) == [0.75, 0, 0.75]


def test_a_locked_list_reads_back_the_same_and_leaves_out_abandoned_packages(folder):
    record.lock(None, None, DAY)
    rows = record.read_list(folder / "2027-01-01.csv")
    assert [r["package"] for r in rows] == ["busy", "quiet", "unscored"]
    by = {r["package"]: r for r in rows}
    assert by["quiet"]["v1"] > by["busy"]["v1"] and by["quiet"]["blend"] > by["busy"]["blend"]
    assert by["unscored"]["v1"] == NEVER and by["unscored"]["last_commit"] == 50
    entry = record.index()[0]
    assert entry["packages"] == 3 and entry["grade_after"] == "2028-01-01"
    assert entry["sha256"] == record.digest(folder / "2027-01-01.csv")


def test_one_list_a_quarter_and_none_before_the_first_day(folder):
    record.lock(None, None, date(2026, 12, 31))
    assert record.index() == []
    record.lock(None, None, DAY)
    record.lock(None, None, date(2027, 1, 2))
    assert [e["locked_on"] for e in record.index()] == ["2027-01-01"]


def test_old_scores_lock_nothing(folder):
    with pytest.raises(SystemExit, match="nothing locked"):
        record.lock(None, None, date(2027, 1, 5))
    assert record.index() == []


def test_a_rehearsal_writes_nothing(folder, monkeypatch):
    rows = [_row("busy", 90, 1)]
    monkeypatch.setattr(record, "load_today", lambda db, lake, today: (rows, today))
    record.lock(None, None, date(2026, 12, 26), rehearse=True)
    assert list(folder.iterdir()) == []


def test_grading_waits_a_year_and_refuses_a_changed_file(folder, monkeypatch):
    record.lock(None, None, DAY)
    monkeypatch.setattr(
        record,
        "outcomes",
        lambda rows, start: {"busy": "healthy", "quiet": "abandoned_silent", "unscored": "unknown"},
    )
    record.grade(date(2028, 1, 1))
    assert "result" not in record.index()[0]
    record.grade(date(2028, 1, 2))
    result = record.index()[0]["result"]
    assert (result["checked"], result["left_out"], result["abandoned"]) == (2, 1, 1)
    assert result["signals"]["v1"]["precision"] == 1
    assert record.site_rows()[0]["random_right"] == 0.5

    entries = record.index()
    del entries[0]["result"]
    record.save_index(entries)
    path = folder / "2027-01-01.csv"
    path.write_text(path.read_text().replace("busy", "busier"))
    with pytest.raises(SystemExit, match="not the file that was locked"):
        record.grade(date(2028, 1, 2))


def test_the_site_shows_when_the_first_list_is_due(folder):
    assert record.site_rows()[0]["state"] == "due"


def test_quarters_cover_a_year_on_each_side():
    edges = record.quarters_around(date(2027, 1, 2))
    assert edges[0] == date(2026, 1, 2) and edges[4] == date(2027, 1, 2)
    assert edges[-1] == date(2028, 1, 2) and len(edges) == 9
