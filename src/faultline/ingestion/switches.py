"""What packages switched to when they dropped a dependency.

When a release of any PyPI package stops requiring A and starts requiring B, that is evidence of a
switch from A to B. This reads five years of releases of every package on PyPI (ClickHouse's public
copy, no account needed), counts those pairs for every A, and keeps the ones that stand out.
Counts are of different publishers, not packages, so one company with 200 packages counts once.
Publishers are compared as hashes and are not stored.

Writes pypi/switches/snapshot=YYYY-MM-DD/part.parquet, one row per (package, switched_to).
The rule was fixed before the first run: docs/evidence/switch-check.md.
"""

import argparse
import csv
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pyarrow as pa
import pyarrow.parquet as pq

from faultline.config import PACKAGES_CSV
from faultline.env import load_dotenv
from faultline.evaluation.clickhouse import query
from faultline.ingestion.downloads import normal
from faultline.lake.store import lake_dir, upload_batch

MIN_PUBLISHERS = 5
MIN_SHARE = 0.05
MIN_LIFT = 5
MOST_SHOWN = 3
COMPANION = 0.8  # added in the same release as a stronger suggestion this often: it came along
# A release that changes more than this many dependencies each way is a rewrite, or a project that
# lists its whole environment. What it added says nothing about what replaced what.
MOST_CHANGED = 3
YEARS = 5
# The free login allows 20 runs an hour of the same query and 10,000 rows an answer, so: few parts,
# and many releases packed into each row.
SHARDS = 16

SCHEMA = pa.schema(
    [
        ("package", pa.string()),
        ("switched_to", pa.string()),
        ("publishers", pa.int64()),  # different publishers that made this switch
        ("recent", pa.int64()),  # of those, in the last 12 months
        ("dropped_by", pa.int64()),  # different publishers that dropped the package
        ("back", pa.int64()),  # different publishers that switched the other way
    ]
)

_NORMAL = "replaceRegexpAll(lower({}), '[-_.]+', '-')"
_NAME = _NORMAL.format("extract(x, '^[A-Za-z0-9._-]+')")


def sql_for(shard: int) -> str:
    """Per release that dropped a dependency: who published it, what went, what came.

    Optional extras are ignored. A dependency that is back in the newest release was not dropped,
    and one that is gone from it was not switched to.
    """
    pkg = _NORMAL.format("name")
    return f"""
WITH releases AS (
    SELECT {pkg} AS pkg, version, min(upload_time) AS at,
        cityHash64(any(multiIf(author_email != '', lower(author_email),
            maintainer_email != '', lower(maintainer_email), {pkg}))) AS who,
        arrayDistinct(arrayMap(x -> {_NAME}, arrayFilter(x -> NOT match(x, '\\\\bextra\\\\s*=='),
            anyIf(requires_dist, notEmpty(requires_dist))))) AS deps
    FROM pypi.projects
    WHERE notEmpty(requires_dist) AND cityHash64({pkg}) % {SHARDS} = {shard}
    GROUP BY pkg, version
),
steps AS (
    SELECT who, at, deps,
        lagInFrame(deps) OVER (PARTITION BY pkg ORDER BY at, version
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS before,
        last_value(deps) OVER (PARTITION BY pkg ORDER BY at, version
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS newest
    FROM releases
)
SELECT groupArray((toString(who),
    arrayFilter(d -> NOT has(deps, d) AND NOT has(newest, d), before) AS dropped,
    arrayFilter(d -> NOT has(before, d) AND has(newest, d), deps) AS added,
    toUInt8(at >= now() - INTERVAL 1 YEAR))) AS events
FROM steps
WHERE at >= now() - INTERVAL {YEARS} YEAR AND notEmpty(dropped)
    AND arrayCount(d -> NOT has(deps, d), before) <= {MOST_CHANGED}
    AND arrayCount(d -> NOT has(before, d), deps) <= {MOST_CHANGED}
GROUP BY who % 100"""


def unpack(rows: list[dict]) -> list[dict]:
    """ClickHouse writes a tuple as a list or as an object, depending on its settings."""
    events = []
    for row in rows:
        for e in row["events"]:
            who, dropped, added, recent = e.values() if isinstance(e, dict) else e
            events.append({"who": who, "dropped": dropped, "added": added, "recent": bool(recent)})
    return events


def count(events: list[dict], tracked: dict[str, str]) -> list[dict]:
    """Suggestions per package, most common first, after the noise filter. Tracked packages keep
    their own spelling.

    A pair is left out when more publishers went the other way, and when nearly all who added it
    added a stronger suggestion in the same release (flask to fastapi brings uvicorn along).
    """
    both = defaultdict(set)  # (package, added, also added) -> publishers
    droppers = defaultdict(set)  # package -> publishers that dropped it
    pairs = defaultdict(set)  # (package, added) -> publishers
    lately = defaultdict(set)  # the same, last 12 months only
    anyone = set()  # publishers that dropped anything
    adders = defaultdict(set)  # added -> publishers that added it while dropping anything
    for e in events:
        who = e["who"]
        anyone.add(who)
        for b in e["added"]:
            adders[b].add(who)
        for a in e["dropped"]:
            droppers[a].add(who)
            for b in e["added"]:
                pairs[a, b].add(who)
                if e["recent"]:
                    lately[a, b].add(who)
                for c in e["added"]:
                    both[a, b, c].add(who)
    found = defaultdict(list)
    for (a, b), who in pairs.items():
        share = len(who) / len(droppers[a])
        usual = len(adders[b]) / len(anyone)
        if len(who) >= MIN_PUBLISHERS and share >= MIN_SHARE and share >= MIN_LIFT * usual:
            found[a].append((len(who), b))

    def shown(a: str) -> list[tuple[int, str]]:
        ranked = sorted(found[a], key=lambda x: (-x[0], x[1]))[:MOST_SHOWN]
        return [
            (n, b)
            for n, b in ranked
            if len(pairs.get((b, a), ())) <= n
            and not any(m > n and len(both[a, b, c]) >= COMPANION * n for m, c in ranked)
        ]

    return [
        {
            "package": tracked.get(a, a),
            "switched_to": tracked.get(b, b),
            "publishers": n,
            "recent": len(lately[a, b]),
            "dropped_by": len(droppers[a]),
            "back": len(pairs.get((b, a), ())),
        }
        for a in sorted(found)
        for n, b in shown(a)
    ]


def run(root: Path, upload: bool) -> None:
    with PACKAGES_CSV.open(encoding="utf-8", newline="") as f:
        tracked = {normal(row["package"]): row["package"] for row in csv.DictReader(f)}
    with httpx.Client(timeout=120) as client, ThreadPoolExecutor(3) as pool:
        # a shard that fails raises, so a partial count is never written
        parts = list(pool.map(lambda s: unpack(query(client, sql_for(s))), range(SHARDS)))
    events = [e for part in parts for e in part]
    rows = count(events, tracked)
    packages = len({r["package"] for r in rows})
    if packages < 200:
        raise SystemExit(f"only {packages} packages have a switch; nothing written")
    snapshot = datetime.now(UTC).date().isoformat()
    path = root / "pypi" / "switches" / f"snapshot={snapshot}" / "part.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), tmp, compression="zstd")
    tmp.replace(path)
    if upload:
        upload_batch([(path, path.relative_to(root).as_posix())], f"pypi switches {snapshot}")
    print(
        f"{len(events)} releases dropped something (largest part {max(map(len, parts))}); "
        f"{len(rows)} switches for {packages} packages",
        file=sys.stderr,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-upload", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    run(lake_dir(), upload=not args.no_upload)


if __name__ == "__main__":
    main()
