"""Count the known, unfixed security advisories affecting each tracked package's newest release.

For each package, PyPI says which release is newest and OSV says which advisories affect exactly
that release (so anything fixed by it is already left out). Only advisories from the PyPI database
(PYSEC) and the GitHub Advisory Database (GHSA) are used, see docs/rules/data-licence.md. The same
problem often has one id in each database, so ids that are aliases of each other count once.
Writes osv/packages/snapshot=YYYY-MM-DD/part.parquet: ids and counts only, no advisory text.
"""

import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pyarrow as pa
import pyarrow.parquet as pq

from faultline.config import PACKAGES_CSV
from faultline.env import load_dotenv
from faultline.ingestion.depsdev import WORKERS, _get, normalise
from faultline.lake.runlog import describe, lake_size, write_run_record
from faultline.lake.store import lake_dir, upload_batch

API = "https://api.osv.dev/v1"
SOURCES = ("GHSA-", "PYSEC-")

SCHEMA = pa.schema(
    [
        ("package", pa.string()),
        ("found", pa.bool_()),
        ("version", pa.string()),
        ("open_advisories", pa.int64()),
        ("advisory_ids", pa.list_(pa.string())),
        ("error", pa.string()),
    ]
)


def count_distinct(ids: list[str], aliases: dict[str, set[str]]) -> int:
    """Number of different problems: ids linked by an alias, directly or in a chain, are one."""
    groups: list[set[str]] = []
    for i in ids:
        group = {i} | aliases.get(i, set())
        for other in [g for g in groups if g & group]:
            group |= other
            groups.remove(other)
        groups.append(group)
    return len(groups)


def fetch(client: httpx.Client, name: str) -> dict:
    package = normalise(name)
    row = {
        "package": package,
        "found": False,
        "version": None,
        "open_advisories": None,
        "advisory_ids": [],
        "error": None,
    }
    resp = _get(client, f"https://pypi.org/pypi/{package}/json")
    if resp is None or resp.status_code != 200:
        row["error"] = "no answer from PyPI" if resp is None else f"PyPI {resp.status_code}"
        return row
    version = resp.json()["info"]["version"]
    ids, aliases = [], {}
    page = None
    while True:
        body = {"package": {"ecosystem": "PyPI", "name": package}, "version": version}
        if page:
            body["page_token"] = page
        try:
            answer = client.post(f"{API}/query", json=body)
            answer.raise_for_status()
        except httpx.HTTPError as exc:
            row["error"] = f"OSV {type(exc).__name__}"
            return row
        doc = answer.json()
        for v in doc.get("vulns") or []:
            if v["id"].startswith(SOURCES) and not v.get("withdrawn"):
                ids.append(v["id"])
                aliases[v["id"]] = set(v.get("aliases") or [])
        page = doc.get("next_page_token")
        if not page:
            break
    return row | {
        "found": True,
        "version": version,
        "open_advisories": count_distinct(ids, aliases),
        "advisory_ids": sorted(set(ids)),
    }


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
        rows = list(pool.map(lambda n: fetch(client, n), names))

    failed = [r["package"] for r in rows if not r["found"]]
    if len(failed) > len(rows) * 0.05:
        raise SystemExit(f"{len(failed)} of {len(rows)} packages failed; snapshot not written")
    path = root / "osv" / "packages" / f"snapshot={snapshot}" / "part.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), tmp, compression="zstd")
    tmp.replace(path)

    record = {
        "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packages": len(names),
        "with_advisories": sum(1 for r in rows if r["open_advisories"]),
        "failed": failed,
        **(lake_size() if upload else {}),
    }
    record_path, record_rel = write_run_record(root, "osv", record)
    if upload:
        upload_batch(
            [(path, path.relative_to(root).as_posix()), (record_path, record_rel)],
            f"OSV {snapshot}: {len(names)} packages",
        )
    print(
        f"{len(names)} packages, {record['with_advisories']} with open advisories, "
        f"{len(failed)} failed; {describe(record)}",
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
