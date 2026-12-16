"""Load the resolved dependency graph of every tracked package from deps.dev.

For each package, deps.dev returns the dependency tree of its newest release: the release itself,
its direct dependencies and the ones below them. Writes three small tables to the lake, each
replaced whole per snapshot date:
  depsdev/packages/snapshot=YYYY-MM-DD/part.parquet  one row per tracked package (version used)
  depsdev/nodes/snapshot=YYYY-MM-DD/part.parquet     one row per package in a tree, with relation
  depsdev/edges/snapshot=YYYY-MM-DD/part.parquet     one row per "A needs B" link in a tree
Requests are paced (a few at a time, a short pause, back off on 429 and 5xx) because deps.dev
states no quota. See docs/rules/graph-model.md for how the graph is used.
"""

import argparse
import csv
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pyarrow as pa
import pyarrow.parquet as pq

from faultline.config import PACKAGES_CSV
from faultline.env import load_dotenv
from faultline.lake.runlog import describe, lake_size, write_run_record
from faultline.lake.store import lake_dir, upload_batch

BASE = "https://api.deps.dev/v3/systems/pypi/packages"
WORKERS = 4
PAUSE = 0.15  # seconds between a worker's requests

PACKAGES = pa.schema(
    [
        ("package", pa.string()),
        ("found", pa.bool_()),
        ("version", pa.string()),
        ("node_count", pa.int64()),
        ("edge_count", pa.int64()),
        ("error", pa.string()),
    ]
)
NODES = pa.schema(
    [
        ("package", pa.string()),
        ("dep", pa.string()),
        ("dep_version", pa.string()),
        ("relation", pa.string()),
    ]
)
EDGES = pa.schema(
    [
        ("package", pa.string()),
        ("from_dep", pa.string()),
        ("to_dep", pa.string()),
        ("requirement", pa.string()),
    ]
)


def normalise(name: str) -> str:
    """PyPI's normalised name, which deps.dev expects."""
    return re.sub(r"[-_.]+", "-", name).lower()


def candidate_versions(doc: dict, limit: int = 3) -> list[str]:
    """The default version first, then the newest published versions that are not deprecated.

    deps.dev has not always analysed the very newest release yet, so the caller tries each in turn.
    """
    versions = doc.get("versions") or []
    ordered = sorted(
        (v for v in versions if not v.get("isDeprecated") and v.get("publishedAt")),
        key=lambda v: v["publishedAt"],
        reverse=True,
    )
    default = [v for v in versions if v.get("isDefault")]
    seen, out = set(), []
    for v in default + ordered:
        name = v["versionKey"]["version"]
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out[:limit]


def parse(package: str, version: str, graph: dict) -> tuple[dict, list[dict], list[dict]]:
    """Turn one deps.dev dependency graph into a package row, node rows and edge rows."""
    raw = graph.get("nodes") or []
    names = [normalise(n["versionKey"]["name"]) for n in raw]
    nodes = [
        {
            "package": package,
            "dep": names[i],
            "dep_version": n["versionKey"].get("version"),
            "relation": n.get("relation", ""),
        }
        for i, n in enumerate(raw)
    ]
    edges = [
        {
            "package": package,
            "from_dep": names[e["fromNode"]],
            "to_dep": names[e["toNode"]],
            "requirement": e.get("requirement", ""),
        }
        for e in (graph.get("edges") or [])
    ]
    row = {
        "package": package,
        "found": True,
        "version": version,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "error": None,
    }
    return row, nodes, edges


def _get(client: httpx.Client, url: str) -> httpx.Response | None:
    """GET with a few retries; back off on 429 and 5xx. None if every try failed."""
    for attempt in range(4):
        time.sleep(PAUSE)
        try:
            resp = client.get(url)
        except httpx.HTTPError:
            time.sleep(2**attempt)
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            time.sleep(2 ** (attempt + 1))
            continue
        return resp
    return None


def fetch(client: httpx.Client, name: str) -> tuple[dict, list[dict], list[dict]]:
    package = normalise(name)

    def missing(why: str) -> tuple[dict, list[dict], list[dict]]:
        row = {
            "package": package,
            "found": False,
            "version": None,
            "node_count": 0,
            "edge_count": 0,
            "error": why,
        }
        return row, [], []

    resp = _get(client, f"{BASE}/{package}")
    if resp is None:
        return missing("no answer")
    if resp.status_code != 200:
        return missing(f"package lookup {resp.status_code}")
    candidates = candidate_versions(resp.json())
    if not candidates:
        return missing("no usable version")
    why = "no answer for dependencies"
    for version in candidates:
        resp = _get(client, f"{BASE}/{package}/versions/{version}:dependencies")
        if resp is None:
            why = "no answer for dependencies"
        elif resp.status_code == 200:
            return parse(package, version, resp.json())
        else:
            why = f"dependencies {resp.status_code}"
    return missing(why)


def run(root: Path, upload: bool, limit: int | None) -> None:
    with PACKAGES_CSV.open(encoding="utf-8", newline="") as f:
        names = [row["package"] for row in csv.DictReader(f)]
    if limit:
        names = names[:limit]
    started = datetime.now(UTC)
    snapshot = started.date().isoformat()
    with (
        httpx.Client(
            timeout=60,
            follow_redirects=True,
            headers={"User-Agent": "faultline-oss research client"},
        ) as client,
        ThreadPoolExecutor(WORKERS) as pool,
    ):
        results = list(pool.map(lambda n: fetch(client, n), names))
    package_rows = [r for r, _, _ in results]
    node_rows = [n for _, nodes, _ in results for n in nodes]
    edge_rows = [e for _, _, edges in results for e in edges]

    files = []
    for table, rows, schema in (
        ("packages", package_rows, PACKAGES),
        ("nodes", node_rows, NODES),
        ("edges", edge_rows, EDGES),
    ):
        path = root / "depsdev" / table / f"snapshot={snapshot}" / "part.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), tmp, compression="zstd")
        tmp.replace(path)
        files.append((path, path.relative_to(root).as_posix()))

    failed = [r["package"] for r in package_rows if not r["found"]]
    record = {
        "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packages": len(names),
        "nodes": len(node_rows),
        "edges": len(edge_rows),
        "distinct_deps": len({n["dep"] for n in node_rows}),
        "failed": failed,
        **(lake_size() if upload else {}),
    }
    record_path, record_rel = write_run_record(root, "depsdev", record)
    if upload:
        upload_batch(
            [*files, (record_path, record_rel)], f"deps.dev {snapshot}: {len(names)} packages"
        )
    print(
        f"{len(names)} packages, {len(node_rows)} nodes ({record['distinct_deps']} distinct), "
        f"{len(edge_rows)} edges, {len(failed)} failed; {describe(record)}",
        file=sys.stderr,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-upload", action="store_true")
    parser.add_argument("--limit", type=int, help="only the first N packages (for a test run)")
    args = parser.parse_args()
    load_dotenv()
    run(lake_dir(), upload=not args.no_upload, limit=args.limit)


if __name__ == "__main__":
    main()
