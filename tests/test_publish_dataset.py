import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ops"))

import publish_dataset as pd


def make_db(path: Path, extra: str = "") -> None:
    con = duckdb.connect(str(path))
    con.execute(
        "create table health_score as select 'pkg' as package, 'o/r' as repo, date '2026-12-01' as as_of, "
        "'v1' as formula_version, 'scored' as status, 'normal' as confidence, 6 as n_components, "
        "55.55 as score, false as graph_terms_included, false as is_archived, false as is_inactive, "
        "3 as maintainer_activity, 0.5 as contributor_retention, 10.0 as responsiveness_hours, "
        "0.9 as pr_flow, 5 as release_recency_days, 2 as bus_factor, 50.0 as pct_maintainer_activity, "
        "50.0 as pct_contributor_retention, 50.0 as pct_responsiveness, 50.0 as pct_pr_flow, "
        "50.0 as pct_release_recency, 50.0 as pct_bus_factor, 55.0 as own_score, 3 as last_commit_days, 50.0 as pct_last_commit, 50.0 as recency_score, "
        "3 as dependencies_total, 20.5 as dependency_risk, 4 as dependents_total, 2 as dependents_direct, 0 as open_advisories" + extra
    )
    con.close()


def test_build_writes_files_and_card(tmp_path):
    db = tmp_path / "t.duckdb"
    make_db(db)
    meta = pd.build(db, tmp_path / "out")
    assert meta["packages"] == 1 and meta["scored"] == 1
    for name in ("scores.parquet", "scores.csv", "meta.json", "README.md"):
        assert (tmp_path / "out" / name).exists()
    card = (tmp_path / "out" / "README.md").read_text(encoding="utf-8")
    assert "license: cc-by-4.0" in card
    assert "Faultline (Dhatri Neerja)" in card


def test_no_column_that_could_identify_a_person_is_exported():
    cols = [c.strip(" ,") for c in pd.PUBLIC_COLUMNS.replace("\n", " ").split(" as ")[1:]]
    names = [c.split()[0].strip(",") for c in cols]
    assert names and not [n for n in names if pd.identifies_people(n)]


def test_guard_flags_person_columns_but_not_bus_factor():
    assert pd.identifies_people("author_login") and pd.identifies_people("actor")
    assert not pd.identifies_people("bus_factor")
