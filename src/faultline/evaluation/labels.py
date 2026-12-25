"""Backtest step 2: was each package abandoned in the 12 months after each cutoff?

The label follows definitions.md. For a cutoff c and the window [c, c + 12 months), a package is
abandoned if its repository was archived in the window, or its newest release by the end of the
window is classified Inactive, or it had no release and no human commit in the whole window.

Packages that already met one of those conditions at c are marked already_abandoned and are not
part of the test: there is nothing left to predict. If a package released nothing and its
repository no longer exists, commits cannot be checked and the label is unknown.

Releases and classifiers come from PyPI (evaluation/pypi_history.py). Commit activity comes from
GitHub, asked one quarter at a time ("is there a commit by a person between these dates?") and
cached per repository, so the job can be stopped and resumed.

Writes data/backtest/labels.csv and prints the base rates.
"""

import csv
import json
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation import pypi_history
from faultline.evaluation.lists import CACHE, OUT

ROOT = Path(__file__).resolve().parents[3]
LABELS = ROOT / "data" / "backtest" / "labels.csv"
ACTIVITY = CACHE / "activity.jsonl"
QUARTERS = [date(y, m, 1) for y in range(2022, 2027) for m in (1, 4, 7, 10)][3:]  # 17 edges
KEEP_IN_RESERVE = 2500  # GraphQL points left for the 30-minute refresh job
GRAPHQL = "https://api.github.com/graphql"


def label(
    cutoff: date,
    releases: list[tuple[date, bool]],
    repo_found: bool,
    archived_on: date | None,
    active_quarters: set[date],
) -> str:
    """One package at one cutoff. releases = (day, is_inactive) per version, any order."""
    start = cutoff.replace(year=cutoff.year - 1)
    end = cutoff.replace(year=cutoff.year + 1)

    def inactive_by(day: date) -> bool:
        before = [r for r in releases if r[0] < day]
        return bool(before) and max(before)[1]

    def silent(a: date, b: date) -> bool:
        released = any(a <= d < b for d, _ in releases)
        committed = any(a <= q < b for q in active_quarters)
        return not released and not committed

    released_before = any(start <= d < cutoff for d, _ in releases)
    if (archived_on and archived_on < cutoff) or inactive_by(cutoff):
        return "already_abandoned"
    if repo_found and silent(start, cutoff):
        return "already_abandoned"
    if archived_on and cutoff <= archived_on < end:
        return "abandoned_archived"
    if inactive_by(end):
        return "abandoned_inactive"
    if any(cutoff <= d < end for d, _ in releases):
        return "healthy"
    if not repo_found:
        return "unknown" if released_before else "already_abandoned"
    return "abandoned_silent" if silent(cutoff, end) else "healthy"


def is_bot(name: str, bots: set[str]) -> bool:
    n = name.lower()
    return n in bots or n.endswith(("[bot]", "-bot"))


def has_human(history: dict, bots: set[str]) -> bool:
    for node in history["nodes"]:
        author = node.get("author") or {}
        name = (author.get("user") or {}).get("login") or author.get("name") or ""
        if not is_bot(name, bots):
            return True
    return False


def _post(client: httpx.Client, q: str) -> dict:
    for attempt in range(5):
        try:
            resp = client.post(GRAPHQL, json={"query": q})
        except httpx.HTTPError:
            time.sleep(2 ** (attempt + 1))
            continue
        if resp.status_code == 200 and resp.json().get("data") is not None:
            return resp.json()
        time.sleep(2 ** (attempt + 1))
    return {}


def _query_for(repo: str, first: int, quarters: list[int], edges: list[date]) -> str:
    owner, name = repo.split("/")
    parts = " ".join(
        f'q{i}: history(first:{first}, since:"{edges[i]}T00:00:00Z", '
        f'until:"{edges[i + 1]}T00:00:00Z"){{ pageInfo{{hasNextPage}} '
        "nodes{ author{ name user{login} } } }"
        for i in quarters
    )
    commits = "defaultBranchRef{ target{ ... on Commit{ " + parts + " } } }"
    return (
        "{ rateLimit{remaining resetAt} "
        f"repository(owner:{json.dumps(owner)}, name:{json.dumps(name)}){{ archivedAt {commits} }} }}"
    )


def fetch_activity(
    client: httpx.Client, repo: str, bots: set[str], edges: list[date] = QUARTERS
) -> dict | None:
    """Archive date and the quarters with a commit by a person. None = could not ask."""
    every = list(range(len(edges) - 1))
    out = _post(client, _query_for(repo, 15, every, edges))
    if not out:
        return None
    errors = out.get("errors") or []
    node = out["data"].get("repository")
    if node is None:
        if any(e.get("type") == "NOT_FOUND" for e in errors):
            return {"repo": repo, "found": False, "archived": None, "active": []}
        return None
    target = ((node.get("defaultBranchRef") or {}).get("target")) or {}
    active, unsure = [], []
    for i in every:
        history = target.get(f"q{i}")
        if not history:
            continue
        if has_human(history, bots):
            active.append(i)
        elif history["pageInfo"]["hasNextPage"]:
            unsure.append(i)
    for i in unsure:  # the newest 15 were all bots: look at the newest 100
        more = _post(client, _query_for(repo, 100, [i], edges))
        t = (((more.get("data") or {}).get("repository") or {}).get("defaultBranchRef") or {}).get(
            "target"
        ) or {}
        if t.get(f"q{i}") and has_human(t[f"q{i}"], bots):
            active.append(i)
    rate = out["data"].get("rateLimit") or {}
    if rate.get("remaining", 9999) < KEEP_IN_RESERVE:
        print(f"allowance low, pausing until it resets ({rate.get('resetAt')})", file=sys.stderr)
        time.sleep(600)
    return {
        "repo": repo,
        "found": True,
        "archived": (node["archivedAt"] or "")[:10] or None,
        "active": [str(edges[i]) for i in sorted(active)],
    }


def load_activity(repos: list[str]) -> dict[str, dict]:
    done = {}
    if ACTIVITY.exists():
        for line in ACTIVITY.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done[row["repo"]] = row
    todo = [r for r in repos if r not in done]
    with (ROOT / "transform" / "seeds" / "bots.csv").open(encoding="utf-8", newline="") as f:
        bots = {row["name"].lower() for row in csv.DictReader(f)}
    headers = {"Authorization": f"Bearer {token('GITHUB_TOKEN')}"}
    with (
        httpx.Client(timeout=90, headers=headers) as client,
        ACTIVITY.open("a", encoding="utf-8", newline="\n") as out,
    ):
        for n, repo in enumerate(todo, start=1):
            row = fetch_activity(client, repo, bots)
            if row is None:
                continue
            done[repo] = row
            out.write(json.dumps(row) + "\n")
            out.flush()
            if n % 100 == 0:
                print(f"{n} of {len(todo)} repositories", file=sys.stderr)
    return done


def load_releases(rows: list[dict]) -> dict[str, list[tuple[date, bool]]]:
    """(day, is_inactive) per release. The Inactive flag is looked up only for the releases that
    can decide a label: the newest one before each cutoff and before the end of each window."""
    history = pypi_history.load_releases(sorted({r["package"] for r in rows}))
    pairs = set()
    for r in rows:
        c = date.fromisoformat(r["cutoff"])
        for day in (c, c.replace(year=c.year + 1)):
            version = pypi_history.newest_before(history[r["package"]], str(day))
            if version:
                pairs.add((r["package"], version))
    meta = pypi_history.version_meta(pairs)
    return {
        name: [
            (date.fromisoformat(at[:10]), bool((meta.get(f"{name}=={v}") or {}).get("inactive")))
            for v, at, _ in releases
        ]
        for name, releases in history.items()
    }


def main() -> None:
    load_dotenv()
    with OUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    releases = load_releases(rows)
    repos = sorted({r["github_repo"] for r in rows})
    activity = load_activity(repos)
    missing = [r for r in repos if r not in activity]
    if missing:
        raise SystemExit(f"{len(missing)} repositories could not be checked yet; run again")

    counts: dict[str, Counter] = {}
    with LABELS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["cutoff", "package", "github_repo", "label"])
        for r in rows:
            a = activity[r["github_repo"]]
            result = label(
                date.fromisoformat(r["cutoff"]),
                releases.get(r["package"], []),
                a["found"],
                date.fromisoformat(a["archived"]) if a["archived"] else None,
                {date.fromisoformat(q) for q in a["active"]},
            )
            writer.writerow([r["cutoff"], r["package"], r["github_repo"], result])
            counts.setdefault(r["cutoff"], Counter())[result] += 1

    print("cutoff      at_risk  abandoned  rate   archived inactive silent | already unknown")
    for cutoff, c in counts.items():
        bad = c["abandoned_archived"] + c["abandoned_inactive"] + c["abandoned_silent"]
        at_risk = bad + c["healthy"]
        print(
            f"{cutoff}  {at_risk:7}  {bad:9}  {100 * bad / at_risk:4.1f}%  "
            f"{c['abandoned_archived']:8} {c['abandoned_inactive']:8} {c['abandoned_silent']:6} | "
            f"{c['already_abandoned']:7} {c['unknown']:7}"
        )


if __name__ == "__main__":
    main()
