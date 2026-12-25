"""Export the derived tables the dashboard reads: scores and a one-row freshness record.

Only package-level derived values leave the lake: no raw events, no people. Run after `dbt run`
and `dbt test`. Output goes to dashboard/sources/faultline/ as CSV.

Run from the repository root:  .venv/Scripts/python ops/export_site_data.py
"""

import argparse
import csv
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

PUBLIC_COLUMNS = """
    package, repo, as_of, formula_version, status, confidence, n_components,
    round(score, 1) as score,
    graph_terms_included, is_archived, is_inactive,
    maintainer_activity, round(contributor_retention, 3) as contributor_retention,
    round(responsiveness_hours, 1) as responsiveness_hours, round(pr_flow, 3) as pr_flow,
    release_recency_days, bus_factor, last_commit_days,
    round(pct_last_commit, 1) as pct_last_commit,
    round(pct_maintainer_activity, 1) as pct_maintainer_activity,
    round(pct_contributor_retention, 1) as pct_contributor_retention,
    round(pct_responsiveness, 1) as pct_responsiveness,
    round(pct_pr_flow, 1) as pct_pr_flow,
    round(pct_release_recency, 1) as pct_release_recency,
    round(pct_bus_factor, 1) as pct_bus_factor,
    round(score_v1, 1) as score_v1, dependencies_total, dependency_risk,
    dependents_total, dependents_direct, open_advisories,
    -- A label for the site, not part of the score: quiet, but widely used and with no known problem
    coalesce(
        (status = 'dormant' or (score < 50 and release_recency_days > 120))
        and dependents_total >= 10
        and not coalesce(is_archived, false)
        and not coalesce(is_inactive, false)
        and coalesce(open_advisories, 0) = 0,
        false
    ) as possibly_stable
"""


# One history per formula, because scores of different versions cannot be compared. The history of
# v1 stays in the lake.
HISTORY = {"v1": "site/score_history.csv", "v2": "site/score_history_v2.csv"}


def update_history(con, lake: Path, out: Path, sync: bool, upload: bool) -> int:
    """Keep one score per package per as_of day, and give the site the whole history.

    The history file lives in the private lake (see HISTORY) so it survives between CI runs. Today's rows replace any earlier rows for the same as_of day. Returns the row count.
    """
    version = con.execute("select max(formula_version) from health_score").fetchone()[0]
    history_rel = HISTORY[version]
    path = lake / history_rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if sync:
        from faultline.lake.store import fetch

        fetch(history_rel, lake)
    new = "select package, cast(as_of as varchar) as as_of, round(score, 1) as score, status from health_score"
    if path.exists():
        sql = (
            f"select * from read_csv('{path.as_posix()}', header=true, all_varchar=true) "
            f"where as_of not in (select distinct cast(as_of as varchar) from health_score) "
            f"union all by name select package, as_of, cast(score as varchar) as score, status from ({new})"
        )
    else:
        sql = f"select package, as_of, cast(score as varchar) as score, status from ({new})"
    tmp = path.with_suffix(".tmp")
    con.execute(
        f"copy ({sql} order by as_of, package) to '{tmp.as_posix()}' (header, delimiter ',')"
    )
    tmp.replace(path)
    (out / "score_history.csv").write_bytes(path.read_bytes())
    rows = con.execute(
        f"select count(*) from read_csv('{path.as_posix()}', header=true)"
    ).fetchone()[0]
    if upload:
        from faultline.lake.store import upload_batch

        upload_batch([(path, history_rel)], "Score history: add the newest day")
    return rows


def export_score_evidence(out: Path) -> None:
    """The figures behind version 2 of the score, for the page that explains it. They are read from
    the committed results, so the page cannot say anything the repository does not."""
    evidence = ROOT / "docs" / "evidence"
    choice, a, b = (
        json.loads((evidence / f"score-v2-{name}.json").read_text(encoding="utf-8"))
        for name in ("choice", "test-a", "test-b")
    )
    rows = [("parts", name, m["right"], "", "") for name, m in choice["one_part_alone"].items()]
    rows += [("sets", name, m["pr_auc"], "", "") for name, m in choice["best"].items()]
    rows += [
        ("sets", "All seven parts", choice["all_seven"]["pr_auc"], "", ""),
        ("sets", "Last commit alone", choice["one_part_alone"]["last commit"]["pr_auc"], "", ""),
        ("sets", "Version 1", choice["v1"]["pr_auc"], "", ""),
    ]
    for step, result in (("test_a", a), ("test_b", b)):
        for part, found in ((step, result), (step + "_active", result["looked_active"])):
            for name, m in found["signals"].items():
                low, high = found["intervals"]["precision"][name]
                rows.append((part, "Version 1" if name == "old" else name, m["precision"], low, high))
    with (out / "score_evidence.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["step", "name", "value", "low", "high"])
        writer.writerows(rows)


def export_links(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    """Direct dependency links between tracked packages, for the package pages."""
    con.execute(
        f"""
        copy (
            with names as (
                select package, regexp_replace(lower(package), '[-_.]+', '-', 'g') as key
                from health_score
            )
            select a.package, b.package as dependency
            from int_dep_depth as d
            join names as a on a.key = d.package
            join names as b on b.key = d.dep
            where d.depth = 1
            order by 1, 2
        ) to '{(out / "dependencies.csv").as_posix()}' (header, delimiter ',')
        """
    )


def export_weak_links(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    """The path to the dependency that sets each package's dependency risk, one row per step."""
    con.execute(
        f"""
        copy (
            with names as (
                select package, round(score, 1) as score,
                    regexp_replace(lower(package), '[-_.]+', '-', 'g') as key
                from health_score
            )
            select a.package, w.step, coalesce(b.package, w.dep) as name,
                b.package is not null as tracked, b.score
            from int_weak_link as w
            join names as a on a.key = w.package
            left join names as b on b.key = w.dep
            order by 1, 2
        ) to '{(out / "weak_links.csv").as_posix()}' (header, delimiter ',')
        """
    )


def export_discovery(
    con: duckdb.DuckDBPyConnection, out: Path, lake: Path, embed, static: Path | None = None
) -> None:
    """The search catalogue, similar packages and licence flags, from the newest PyPI load."""
    from faultline import discovery

    snapshots = sorted((lake / "pypi" / "about").glob("snapshot=*/part.parquet"))
    if not snapshots:
        raise SystemExit("no pypi/about table in the lake; run faultline.ingestion.pypi_metadata")
    rows = duckdb.execute(
        "select package, summary, keywords, license from read_parquet(?) order by package",
        [snapshots[-1].as_posix()],
    ).fetchall()
    tracked = {
        _key(name): name for (name,) in con.execute("select package from health_score").fetchall()
    }
    rows = [(tracked[_key(p)], s, k, lic) for p, s, k, lic in rows if _key(p) in tracked]

    def write(name: str, header: list[str], data) -> None:
        with (out / name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(data)

    write("catalog.csv", ["package", "summary", "keywords", "license"], rows)
    described = [(p, f"{s}. {k}") for p, s, k, _ in rows if s]
    write(
        "similar.csv",
        ["package", "similar", "similarity"],
        discovery.similar([p for p, _ in described], embed([t for _, t in described])),
    )
    if static is not None:
        # for the opt-in meaning-based search: one vector per catalogue row, in this order
        static.mkdir(parents=True, exist_ok=True)
        texts = [discovery.search_text(p, s, k) for p, s, k, _ in rows]
        (static / "names.json").write_text(json.dumps([p for p, *_ in rows]), encoding="utf-8")
        (static / "vectors.bin").write_bytes(discovery.quantise(embed(texts)))
    licence = {_key(p): lic for p, _, _, lic in rows}
    flags = [
        (tracked[p], tracked[dep], licence[dep], depth)
        for p, dep, depth in con.execute(
            "select package, dep, depth from int_dep_depth order by package, depth, dep"
        ).fetchall()
        if p in tracked
        and dep in tracked
        and discovery.permissive(licence.get(p, ""))
        and discovery.strong_copyleft(licence.get(dep, ""))
    ]
    write("licence_flags.csv", ["package", "dependency", "dependency_license", "depth"], flags)


def export_switches(con: duckdb.DuckDBPyConnection, out: Path, lake: Path) -> None:
    """What others switched to, with any known problem of the package they switched to."""
    snapshots = sorted((lake / "pypi" / "switches").glob("snapshot=*/part.parquet"))
    if not snapshots:
        raise SystemExit("no pypi/switches table in the lake; run faultline.ingestion.switches")
    con.execute(
        f"""copy (
            select s.package, s.switched_to, s.publishers, s.recent, s.dropped_by,
                t.package is not null as tracked, round(t.score, 1) as score,
                case when t.is_archived then 'archived on GitHub'
                    when t.is_inactive then 'not active on PyPI'
                    when t.open_advisories > 0 then 'unfixed security advisory' end as caution
            from read_parquet('{snapshots[-1].as_posix()}') as s
            join health_score as h on h.package = s.package
            left join health_score as t on t.package = s.switched_to
            order by s.package, s.publishers desc, s.switched_to
        ) to '{(out / "switches.csv").as_posix()}' (header, delimiter ',')"""
    )


def export_record(out: Path) -> None:
    """The forecast record: one line per locked list."""
    from faultline.record import site_rows

    rows = site_rows()
    with (out / "record.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _key(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


def export_trends(con: duckdb.DuckDBPyConnection, out: Path, lake: Path) -> None:
    """Rising downloads, releases after a long silence, launch-year cohorts, the PR funnel."""
    snapshots = sorted((lake / "pypi" / "downloads").glob("snapshot=*/part.parquet"))
    if not snapshots:
        raise SystemExit("no pypi/downloads table in the lake; run faultline.ingestion.downloads")
    tables = {
        # at least 100k downloads in the earlier window, so a small package cannot top the list
        "rising.csv": f"""
            select d.package, d.last_90_days, d.previous_90_days,
                round(d.last_90_days / d.previous_90_days, 2) as growth,
                round(h.score, 1) as score
            from read_parquet('{snapshots[-1].as_posix()}') as d
            join health_score as h on h.package = d.package
            where d.previous_90_days >= 100000 and d.last_90_days >= 1.5 * d.previous_90_days
            order by growth desc, d.package limit 30""",
        "returned.csv": "select * from site_returned order by released_on desc, package",
        "cohorts.csv": "select * from site_cohorts order by cohort = 'Before 2014' desc, cohort",
        "pr_funnel.csv": "select * from site_pr_funnel order by step",
    }
    for name, sql in tables.items():
        con.execute(f"copy ({sql}) to '{(out / name).as_posix()}' (header, delimiter ',')")


def export_criticality(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    """PageRank rank of each tracked package in the dependency graph, for the package pages."""
    from faultline.graph_compute.criticality import ranks

    links = con.execute("select package, dep from int_dep_depth where depth = 1").fetchall()
    names = {
        key: name
        for name, key in con.execute(
            "select package, regexp_replace(lower(package), '[-_.]+', '-', 'g') from health_score"
        ).fetchall()
    }
    ranked = ranks(links, set(names))
    with (out / "criticality.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["package", "criticality_rank", "ranked_packages"])
        for key, rank in sorted(ranked.items(), key=lambda kv: (kv[1], kv[0])):
            writer.writerow([names[key], rank, len(ranked)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync-history", action="store_true", help="fetch the saved history first")
    parser.add_argument("--upload-history", action="store_true", help="save the history back")
    parser.add_argument("--db", default=str(ROOT / "data" / "faultline.duckdb"))
    parser.add_argument("--out", default=str(ROOT / "dashboard" / "sources" / "faultline"))
    parser.add_argument("--lake", default=str(ROOT / "data" / "lake"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(args.db, read_only=True)

    con.execute(
        f"copy (select {PUBLIC_COLUMNS} from health_score order by package) "
        f"to '{(out / 'scores.csv').as_posix()}' (header, delimiter ',')"
    )
    export_links(con, out)
    export_weak_links(con, out)
    export_criticality(con, out)
    lake = Path(args.lake)
    from faultline.discovery import embed

    export_discovery(con, out, lake, embed, ROOT / "dashboard" / "static" / "search")
    export_switches(con, out, lake)
    export_record(out)
    export_score_evidence(out)
    export_trends(con, out, lake)
    history_rows = update_history(con, lake, out, args.sync_history, args.upload_history)
    print(f"score history: {history_rows} rows")
    from faultline import changes

    static = ROOT / "dashboard" / "static"
    new = changes.update(con, lake, out, static, args.sync_history, args.upload_history)
    print(f"changes: {new} new")
    reach = con.execute(
        f"select max(reached_at) from read_parquet('{(lake / 'refresh_reach').as_posix()}/**/*.parquet')"
    ).fetchone()[0]
    state = json.loads((lake / "state" / "refresh.json").read_text(encoding="utf-8"))
    as_of, version = con.execute(
        "select max(as_of), max(formula_version) from health_score"
    ).fetchone()
    counts = dict(con.execute("select status, count(*) from health_score group by 1").fetchall())
    meta = {
        "built_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "as_of": str(as_of),
        "formula_version": version,
        "refresh_reached": str(reach),
        "repos_waiting": len(state.get("pending", {})),
        "packages": sum(counts.values()),
        "scored": counts.get("scored", 0),
        "dormant": counts.get("dormant", 0),
        "insufficient_data": counts.get("insufficient_data", 0),
        "unmapped": counts.get("unmapped", 0),
    }
    (out / "meta.csv").write_text(
        ",".join(meta) + "\n" + ",".join(str(v) for v in meta.values()) + "\n", encoding="utf-8"
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
