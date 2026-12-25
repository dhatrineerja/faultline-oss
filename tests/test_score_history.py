import importlib.util
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("export_site_data", ROOT / "ops" / "export_site_data.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def _con(as_of: str, scores: dict, version: str = "v2"):
    con = duckdb.connect()
    con.execute("create table health_score (package varchar, as_of date, score double, status varchar, formula_version varchar)")
    for package, score in scores.items():
        con.execute("insert into health_score values (?, ?, ?, 'scored', ?)", [package, as_of, score, version])
    return con


def test_history_adds_a_day_and_replaces_the_same_day(tmp_path):
    lake, out = tmp_path / "lake", tmp_path / "out"
    out.mkdir()
    assert export.update_history(_con("2026-12-15", {"a": 50.0, "b": 60.0}), lake, out, False, False) == 2
    # same day again with a changed score: replaced, not duplicated
    assert export.update_history(_con("2026-12-15", {"a": 55.0, "b": 60.0}), lake, out, False, False) == 2
    # a new day: added
    assert export.update_history(_con("2026-12-16", {"a": 56.0, "b": 61.0}), lake, out, False, False) == 4
    rows = (out / "score_history.csv").read_text().splitlines()
    assert rows[0] == "package,as_of,score,status"
    assert "a,2026-12-15,55.0,scored" in rows
    assert "a,2026-12-16,56.0,scored" in rows


def test_versions_never_share_a_history(tmp_path):
    lake, out = tmp_path / "lake", tmp_path / "out"
    out.mkdir()
    export.update_history(_con("2026-12-15", {"a": 50.0}, "v1"), lake, out, False, False)
    assert export.update_history(_con("2026-12-16", {"a": 80.0}), lake, out, False, False) == 1
    assert "2026-12-15" not in (out / "score_history.csv").read_text()
    assert (lake / export.HISTORY["v1"]).exists()
