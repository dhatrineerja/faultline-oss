"""Backtest step 4a: build the lake as it would have looked on a cutoff date.

The score models are not changed for the backtest. Instead this writes a folder in the same shape
as the live lake, holding only what was knowable before the cutoff, and the same dbt models are run
on it (evaluation/scores.py). Everything that could leak the future is handled here:

- pull requests and issues opened on or after the cutoff are left out
- a merge, close, comment or review on or after the cutoff has not happened yet
- commits and releases on or after the cutoff are left out
- a repository is archived only if it was archived before the cutoff
- PyPI releases, the Inactive flag and dependencies come from releases published before the cutoff
- only advisories published before the cutoff count
"""

import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from faultline.ingestion.backfill import SCHEMAS
from faultline.ingestion.depsdev import EDGES, normalise
from faultline.ingestion.depsdev import PACKAGES as DEP_PACKAGES
from faultline.ingestion.osv import SCHEMA as OSV_SCHEMA
from faultline.ingestion.pypi_metadata import PACKAGES as PYPI_PACKAGES
from faultline.ingestion.pypi_metadata import RELEASES as PYPI_RELEASES

HISTORY_START = date(2022, 10, 1)
MAX_DEPTH = 12


@dataclass
class Package:
    """What PyPI and OSV said about one package as of the cutoff."""

    releases: list[tuple[str, str]] = field(default_factory=list)  # (version, ISO upload time)
    inactive: bool = False
    requires: list[str] = field(default_factory=list)  # requires_dist of the newest release
    advisories: int = 0


def requirement_names(requires_dist: list[str]) -> list[str]:
    """Package names from requires_dist lines, without the ones only needed for an extra."""
    names = set()
    for line in requires_dist:
        spec, _, marker = line.partition(";")
        if re.search(r"\bextra\b", marker):
            continue
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", spec)
        if match:
            names.add(normalise(match.group(1)))
    return sorted(names)


def tree_edges(root: str, direct: dict[str, list[str]]) -> list[dict]:
    """Every "A needs B" link in root's dependency tree."""
    edges, seen, level = [], {root}, [root]
    for _ in range(MAX_DEPTH):
        following = []
        for node in level:
            for dep in direct.get(node, []):
                edges.append({"package": root, "from_dep": node, "to_dep": dep, "requirement": ""})
                if dep not in seen:
                    seen.add(dep)
                    following.append(dep)
        level = following
    return edges


def _github_queries(history: Path, cutoff: date) -> dict[str, str]:
    t = f"'{cutoff}T00:00:00Z'"
    last = f"'{cutoff}T00:00:00Z'"

    def src(table: str) -> str:
        return f"read_parquet('{(history / table).as_posix()}/*.parquet')"

    def before(col: str) -> str:
        return f"case when {col} < {t} then {col} end"

    def replies(col: str) -> str:
        return (
            f"cast(to_json(list_filter(json_transform({col}, "
            """'[{"at":"VARCHAR","assoc":"VARCHAR","by":"VARCHAR"}]'), """
            f"lambda x: x.at < {t})) as varchar)"
        )

    return {
        "prs": f"""
            select tracked_repo, number, created_at, least(updated_at, {last}) as updated_at,
                {before("merged_at")} as merged_at, {before("closed_at")} as closed_at,
                case when merged_at < {t} then 'MERGED' when closed_at < {t} then 'CLOSED'
                     else 'OPEN' end as state,
                false as is_draft, author,
                case when merged_at < {t} then merged_by end as merged_by,
                {replies("first_comments")} as first_comments,
                {replies("first_reviews")} as first_reviews
            from {src("prs")}
            where created_at < {t} and tracked_repo in (select repo from wanted)
            qualify row_number() over (
                partition by tracked_repo, number order by updated_at desc) = 1
            order by tracked_repo, number""",
        "issues": f"""
            select tracked_repo, number, created_at, least(updated_at, {last}) as updated_at,
                {before("closed_at")} as closed_at,
                case when closed_at < {t} then 'CLOSED' else 'OPEN' end as state, author,
                {replies("first_comments")} as first_comments
            from {src("issues")}
            where created_at < {t} and tracked_repo in (select repo from wanted)
            qualify row_number() over (
                partition by tracked_repo, number order by updated_at desc) = 1
            order by tracked_repo, number""",
        "commits": f"""
            select distinct * from {src("commits")}
            where committed_at < {t} and tracked_repo in (select repo from wanted)
            order by tracked_repo, oid""",
        "releases": f"""
            select distinct * from {src("releases")}
            where published_at < {t} and tracked_repo in (select repo from wanted)
            order by tracked_repo, tag_name""",
    }


def build(
    out: Path,
    cutoff: date,
    packages: list[tuple[str, str]],
    history: Path,
    archived: dict[str, date | None],
    pypi: dict[str, Package],
) -> None:
    """Write out/lake and out/config for one cutoff. packages = (package, repo) in that list."""
    if out.exists():
        shutil.rmtree(out)
    lake, config = out / "lake", out / "config"
    config.mkdir(parents=True)
    snap = f"snapshot={date.fromordinal(cutoff.toordinal() - 1)}"

    def write(folder: str, table: pa.Table, name: str = "part.parquet") -> None:
        path = lake / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, path, compression="zstd")

    con = duckdb.connect()
    con.register("wanted", pa.table({"repo": sorted({r for _, r in packages})}))
    for table, query in _github_queries(history, cutoff).items():
        rows = con.sql(query).to_arrow_table().select(SCHEMAS[table].names)
        write(f"backfill/{table}/{snap}", rows.cast(SCHEMAS[table]))
        write(f"refresh/{table}", SCHEMAS[table].empty_table(), "empty.parquet")

    repo_rows = (
        con.sql(
            f"""select * from read_parquet('{(history / "repos").as_posix()}/*.parquet')
                where tracked_repo in (select repo from wanted)
                qualify row_number() over (partition by tracked_repo) = 1
                order by tracked_repo"""
        )
        .to_arrow_table()
        .to_pylist()
    )
    for row in repo_rows:
        day = archived.get(row["tracked_repo"])
        row["is_archived"] = bool(day and day < cutoff)
        row["name_with_owner"] = row["tracked_repo"]  # today's name may postdate a rename
        row["pushed_at"] = None
    write(f"backfill/repos/{snap}", pa.Table.from_pylist(repo_rows, schema=SCHEMAS["repos"]))
    write("refresh/repos", SCHEMAS["repos"].empty_table(), "empty.parquet")
    stamp = pa.timestamp("us")
    write("events_api", pa.schema([("created_at", stamp)]).empty_table(), "empty.parquet")
    write("refresh_reach", pa.schema([("reached_at", stamp)]).empty_table(), "empty.parquet")

    limit = f"{cutoff}T00:00:00"
    package_rows, release_rows, dep_rows, osv_rows = [], [], [], []
    direct = {}
    for name, _ in sorted(packages):
        info = pypi.get(name, Package())
        known = sorted((at, v) for v, at in info.releases if at < limit)
        package_rows.append(
            {
                "package": name,
                "found": bool(known),
                "inactive": info.inactive,
                "latest_version": known[-1][1] if known else None,
                "release_count": len(known),
                "first_release_at": known[0][0] if known else None,
                "last_release_at": known[-1][0] if known else None,
            }
        )
        release_rows += [
            {"package": name, "version": v, "uploaded_at": at, "yanked": False} for at, v in known
        ]
        direct[name] = requirement_names(info.requires)
        osv_rows.append(
            {
                "package": name,
                "found": bool(known),
                "version": known[-1][1] if known else None,
                "open_advisories": info.advisories,
                "advisory_ids": [],
                "error": None,
            }
        )
    edge_rows = []
    for row in package_rows:
        edges = tree_edges(row["package"], direct) if row["found"] else []
        edge_rows += edges
        dep_rows.append(
            {
                "package": row["package"],
                "found": row["found"],
                "version": row["latest_version"],
                "node_count": len({e["to_dep"] for e in edges}) + 1,
                "edge_count": len(edges),
                "error": None,
            }
        )
    write(f"pypi/packages/{snap}", pa.Table.from_pylist(package_rows, schema=PYPI_PACKAGES))
    write(f"pypi/releases/{snap}", pa.Table.from_pylist(release_rows, schema=PYPI_RELEASES))
    write(f"depsdev/packages/{snap}", pa.Table.from_pylist(dep_rows, schema=DEP_PACKAGES))
    write(f"depsdev/edges/{snap}", pa.Table.from_pylist(edge_rows, schema=EDGES))
    write(f"osv/packages/{snap}", pa.Table.from_pylist(osv_rows, schema=OSV_SCHEMA))

    with (config / "packages.csv").open("w", encoding="utf-8", newline="\n") as f:
        f.write("package,github_repo,added_on,selection_reason\n")
        for name, repo in sorted(packages):
            f.write(f"{name},{repo},{cutoff},backtest\n")
    (out / "cutoff.json").write_text(json.dumps({"cutoff": str(cutoff)}), encoding="utf-8")
