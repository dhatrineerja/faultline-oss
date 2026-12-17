"""Backtest step 1: rebuild the tracked set as it would have been at each cutoff.

For each cutoff, PyPI projects are ranked by downloads in the 30 days before it, and the top 2,000
that have a GitHub repository are kept (definitions.md). The repository comes from the links on the
newest release published before the cutoff. Where that release had no usable link, the package's
link today is used instead and the row says so (mapped_by = later), because which repository a
package lives in is identity, not a signal about its health.

Both inputs come from ClickHouse's public PyPI dataset, which needs no account.
Writes config/backtest/packages.csv.
"""

import csv
import json
import sys
from datetime import date, timedelta

import httpx

from faultline.evaluation.clickhouse import query
from faultline.ingestion.depsdev import normalise
from faultline.sources.pypi_packages import CONFIG_DIR, github_repo, load_overrides

CUTOFFS = [date(y, m, 1) for y in (2023, 2024, 2025) for m in (1, 4, 7, 10)][3:]
TARGET = 2000
CANDIDATES = 3500
OUT = CONFIG_DIR / "backtest" / "packages.csv"
CACHE = CONFIG_DIR.parent / "data" / "backtest" / "cache"


def info_from(project_urls: list[str], home_page: str) -> dict:
    """ClickHouse stores links as "Label, url" strings; github_repo() wants PyPI's JSON shape."""
    urls = {}
    for entry in project_urls:
        label, _, url = entry.partition(",")
        urls[label.strip()] = url.strip()
    return {"project_urls": urls, "home_page": home_page}


def top_projects(client: httpx.Client, cutoff: date) -> list[str]:
    cached = CACHE / f"top-{cutoff}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    rows = query(
        client,
        "SELECT project FROM pypi.pypi_downloads_per_day "
        f"WHERE date >= '{cutoff - timedelta(days=30)}' AND date < '{cutoff}' "
        f"GROUP BY project ORDER BY sum(count) DESC, project LIMIT {CANDIDATES}",
    )
    names = [normalise(r["project"]) for r in rows]
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(names), encoding="utf-8")
    return names


def repos_as_of(client: httpx.Client, names: list[str], before: str) -> dict[str, str]:
    quoted = ",".join("'" + n.replace("'", "") + "'" for n in names)
    rows = query(
        client,
        "SELECT replaceRegexpAll(lower(name), '[-_.]+', '-') AS key, "
        "argMax(tuple(project_urls, home_page), upload_time) AS links "
        f"FROM pypi.projects WHERE key IN ({quoted}) AND upload_time < '{before}' GROUP BY key",
    )
    found = {}
    for r in rows:
        links = r["links"]
        if isinstance(links, str):
            links = json.loads(links)
        urls, home = links if isinstance(links, list) else list(links.values())
        repo = github_repo(info_from(urls, home))
        if repo:
            found[r["key"]] = repo.lower()
    return found


def main() -> None:
    overrides = {normalise(k): v.lower() for k, v in load_overrides().items()}
    out_rows = []
    with httpx.Client(timeout=180) as client:
        ranked = {c: top_projects(client, c) for c in CUTOFFS}
        union = sorted({n for names in ranked.values() for n in names})
        later = repos_as_of(client, union, "2100-01-01")
        for cutoff, names in ranked.items():
            then = repos_as_of(client, names, str(cutoff))
            kept = 0
            for rank, name in enumerate(names, start=1):
                if name in overrides:
                    repo, how = overrides[name], "override"
                elif name in then:
                    repo, how = then[name], "at_cutoff"
                elif name in later:
                    repo, how = later[name], "later"
                else:
                    continue
                out_rows.append([cutoff, rank, name, repo, how])
                kept += 1
                if kept == TARGET:
                    break
            print(f"{cutoff}: {kept} packages, lowest rank used {rank}", file=sys.stderr)
            if kept < TARGET:
                raise SystemExit(f"{cutoff}: only {kept} mapped, raise CANDIDATES")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["cutoff", "download_rank", "package", "github_repo", "mapped_by"])
        writer.writerows(out_rows)
    print(f"wrote {len(out_rows)} rows to {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
