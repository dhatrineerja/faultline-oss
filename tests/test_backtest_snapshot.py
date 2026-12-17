"""The snapshot builder is the only place the future could leak into a backtest score."""

import json
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq

from faultline.evaluation.snapshot import Package, build, requirement_names, tree_edges
from faultline.ingestion.backfill import SCHEMAS

CUTOFF = date(2024, 1, 1)
R = "o/r"
BEFORE, AFTER = "2023-11-10T10:00:00Z", "2024-02-10T10:00:00Z"


def reply(at, by):
    return {"at": at, "assoc": "MEMBER", "by": by}


def pr(number, created, merged=None, replies=()):
    return {
        "tracked_repo": R,
        "number": number,
        "created_at": created,
        "updated_at": merged or created,
        "merged_at": merged,
        "closed_at": merged,
        "state": "MERGED" if merged else "OPEN",
        "is_draft": False,
        "author": "ann",
        "merged_by": "bob" if merged else None,
        "first_comments": json.dumps(list(replies)),
        "first_reviews": "[]",
    }


def history(path, extra_future=False):
    tables = {
        "repos": [
            {
                "tracked_repo": R,
                "name_with_owner": "O/R",
                "is_archived": True,
                "pushed_at": AFTER if extra_future else BEFORE,
                "prs_truncated": False,
                "issues_truncated": False,
                "commits_truncated": False,
            }
        ],
        "prs": [pr(1, BEFORE, merged=AFTER, replies=[reply(BEFORE, "bob")])],
        "issues": [],
        "commits": [
            {
                "tracked_repo": R,
                "oid": "a1",
                "committed_at": BEFORE,
                "author_login": "ann",
                "author_name": "Ann",
            }
        ],
        "releases": [],
    }
    if extra_future:
        tables["prs"] = [
            pr(
                1,
                BEFORE,
                merged="2025-06-01T00:00:00Z",
                replies=[reply(BEFORE, "bob"), reply(AFTER, "eve")],
            ),
            pr(2, AFTER, merged=AFTER),
        ]
        tables["issues"] = [
            {
                "tracked_repo": R,
                "number": 3,
                "created_at": AFTER,
                "updated_at": AFTER,
                "closed_at": None,
                "state": "OPEN",
                "author": "eve",
                "first_comments": "[]",
            }
        ]
        tables["commits"].append({**tables["commits"][0], "oid": "b2", "committed_at": AFTER})
        tables["releases"].append(
            {
                "tracked_repo": R,
                "tag_name": "v9",
                "published_at": AFTER,
                "is_prerelease": False,
                "author": "ann",
            }
        )
    for table, rows in tables.items():
        (path / table).mkdir(parents=True)
        pq.write_table(
            pa.Table.from_pylist(rows, schema=SCHEMAS[table]), path / table / "p.parquet"
        )
    return path


def make(tmp_path, name, future):
    releases = [("1.0", "2023-05-01T00:00:00")]
    if future:
        releases.append(("2.0", "2024-03-01T00:00:00"))
    out = tmp_path / name
    build(
        out,
        CUTOFF,
        [("pkg", R)],
        history(tmp_path / f"{name}-history", extra_future=future),
        {R: date(2025, 1, 1) if future else None},
        {"pkg": Package(releases=releases)},
    )
    return {
        p.relative_to(out).as_posix(): pq.read_table(p).to_pylist()
        for p in sorted(out.rglob("*.parquet"))
    }


def test_adding_future_data_changes_nothing(tmp_path):
    assert make(tmp_path, "clean", future=False) == make(tmp_path, "poisoned", future=True)


def test_a_pull_request_merged_later_is_still_open(tmp_path):
    tables = make(tmp_path, "s", future=False)
    (row,) = tables["lake/backfill/prs/snapshot=2023-12-31/part.parquet"]
    assert row["state"] == "OPEN" and row["merged_at"] is None and row["merged_by"] is None
    assert json.loads(row["first_comments"]) == [reply(BEFORE, "bob")]


def test_archived_only_if_it_was_archived_by_then(tmp_path):
    h = history(tmp_path / "h")
    for day, expected in ((date(2023, 6, 1), True), (date(2024, 6, 1), False)):
        out = tmp_path / str(day)
        build(out, CUTOFF, [("pkg", R)], h, {R: day}, {})
        (row,) = pq.read_table(
            out / "lake/backfill/repos/snapshot=2023-12-31/part.parquet"
        ).to_pylist()
        assert row["is_archived"] is expected


def test_requirement_names_skip_extras():
    lines = [
        "urllib3<3,>=1.21",
        "PySocks!=1.5.7 ; extra == 'socks'",
        "typing_extensions; python_version < '3.11'",
    ]
    assert requirement_names(lines) == ["typing-extensions", "urllib3"]


def test_tree_edges_follow_the_chain_and_survive_cycles():
    edges = tree_edges("a", {"a": ["b"], "b": ["c"], "c": ["a"]})
    assert [(e["from_dep"], e["to_dep"]) for e in edges] == [("a", "b"), ("b", "c"), ("c", "a")]
