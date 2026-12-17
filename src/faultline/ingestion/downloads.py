"""Load how many times each tracked package was downloaded in the last 90 days and the 90 before.

Source: ClickHouse's public copy of PyPI's download counts (no account needed). Writes
pypi/downloads/snapshot=YYYY-MM-DD/part.parquet, one row per package, for the Trends page.
"""

import argparse
import csv
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pyarrow as pa
import pyarrow.parquet as pq

from faultline.config import PACKAGES_CSV
from faultline.env import load_dotenv
from faultline.evaluation.clickhouse import query
from faultline.lake.store import lake_dir, upload_batch

SCHEMA = pa.schema(
    [("package", pa.string()), ("last_90_days", pa.int64()), ("previous_90_days", pa.int64())]
)


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


def sql_for(names: list[str]) -> str:
    inside = ", ".join(f"'{n}'" for n in names if re.fullmatch(r"[a-z0-9-]+", n))
    return (
        "SELECT project, sumIf(count, date >= today() - 90) AS recent, "
        "sumIf(count, date < today() - 90) AS previous FROM pypi.pypi_downloads_per_day "
        f"WHERE date >= today() - 180 AND date < today() AND project IN ({inside}) GROUP BY project"
    )


def rows_for(names: list[str], answer: list[dict]) -> list[dict]:
    """One row per tracked name that the dataset knows. ClickHouse returns big sums as strings."""
    found = {r["project"]: r for r in answer}
    return [
        {
            "package": name,
            "last_90_days": int(found[normal(name)]["recent"]),
            "previous_90_days": int(found[normal(name)]["previous"]),
        }
        for name in names
        if normal(name) in found
    ]


def run(root: Path, upload: bool) -> None:
    with PACKAGES_CSV.open(encoding="utf-8", newline="") as f:
        names = [row["package"] for row in csv.DictReader(f)]
    with httpx.Client(timeout=180) as client:
        rows = rows_for(names, query(client, sql_for([normal(n) for n in names])))
    if len(rows) < len(names) * 0.9:
        raise SystemExit(f"only {len(rows)} of {len(names)} packages answered; nothing written")
    snapshot = datetime.now(UTC).date().isoformat()
    path = root / "pypi" / "downloads" / f"snapshot={snapshot}" / "part.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), tmp, compression="zstd")
    tmp.replace(path)
    if upload:
        upload_batch([(path, path.relative_to(root).as_posix())], f"pypi downloads {snapshot}")
    print(f"{len(rows)} of {len(names)} packages", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-upload", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    run(lake_dir(), upload=not args.no_upload)


if __name__ == "__main__":
    main()
