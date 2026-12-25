"""The unseen packages that version 2 of the score is tested on (docs/rules/score-v2.md).

At each of the four reporting cutoffs the backtest used the 2,000 most downloaded packages. This
takes the ones ranked below them, down to place 6,000 of the same download ranking, and drops every
package and every repository that appears anywhere in the backtest. What is left played no part in
choosing either version of the score.

  python -m faultline.evaluation.fresh        writes config/backtest/fresh_packages.csv
"""

import csv
import json
import random
import sys
from datetime import date, timedelta

import httpx

from faultline.evaluation.clickhouse import query
from faultline.evaluation.lists import CACHE, CUTOFFS, OUT, repos_as_of
from faultline.ingestion.depsdev import normalise
from faultline.sources.pypi_packages import CONFIG_DIR, load_overrides

FRESH = CONFIG_DIR / "backtest" / "fresh_packages.csv"
REPORT = CUTOFFS[5:]
DEEPEST = 6000
SAMPLE = 900
SEED = 2026


def ranking(client: httpx.Client, cutoff: date) -> list[str]:
    cached = CACHE / f"deep-{cutoff}.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    rows = query(
        client,
        "SELECT project FROM pypi.pypi_downloads_per_day "
        f"WHERE date >= '{cutoff - timedelta(days=30)}' AND date < '{cutoff}' "
        f"GROUP BY project ORDER BY sum(count) DESC, project LIMIT {DEEPEST}",
    )
    names = [normalise(r["project"]) for r in rows]
    cached.write_text(json.dumps(names), encoding="utf-8")
    return names


def pick(
    ranked: list[str],
    then: dict[str, str],
    later: dict[str, str],
    seen_packages: set[str],
    seen_repos: set[str],
) -> list[tuple[int, str, str, str]]:
    """(rank, package, repository, how it was mapped) of the packages the backtest never used."""
    out = []
    for rank, name in enumerate(ranked, start=1):
        repo, how = (then[name], "at_cutoff") if name in then else (later.get(name), "later")
        if repo and name not in seen_packages and repo not in seen_repos:
            out.append((rank, name, repo, how))
    return out


def sample() -> list[str]:
    """The repositories of test B, in a fixed random order, so that a download that stops early
    still leaves a random sample."""
    with FRESH.open(encoding="utf-8", newline="") as f:
        repos = sorted({r["github_repo"] for r in csv.DictReader(f)})
    return random.Random(SEED).sample(repos, SAMPLE)


def main() -> None:
    with OUT.open(encoding="utf-8", newline="") as f:
        used = list(csv.DictReader(f))
    seen_packages = {normalise(r["package"]) for r in used}
    seen_packages |= {normalise(k) for k in load_overrides()}
    seen_repos = {r["github_repo"] for r in used}
    rows = []
    with httpx.Client(timeout=180) as client:
        ranked = {c: ranking(client, c) for c in REPORT}
        names = sorted({n for r in ranked.values() for n in r} - seen_packages)
        # in parts, because one answer holds at most 10,000 rows and a query has a length limit
        parts = [names[i : i + 3000] for i in range(0, len(names), 3000)]
        later = {k: v for p in parts for k, v in repos_as_of(client, p, "2100-01-01").items()}
        for cutoff, order in ranked.items():
            wanted = sorted(set(order) & set(names))
            parts = [wanted[i : i + 3000] for i in range(0, len(wanted), 3000)]
            then = {k: v for p in parts for k, v in repos_as_of(client, p, str(cutoff)).items()}
            found = pick(order, then, later, seen_packages, seen_repos)
            rows += [(cutoff, *r) for r in found]
            print(f"{cutoff}: {len(found)} unseen packages", file=sys.stderr)
    with FRESH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["cutoff", "download_rank", "package", "github_repo", "mapped_by"])
        writer.writerows(rows)
    print(
        f"{len({r[2] for r in rows})} packages, {len({r[3] for r in rows})} repositories",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
