"""Stars each repository had on each reporting cutoff, for the "fewest stars" comparison.

GitHub records when every star was given. For most repositories the count on a date is found by
binary search over the pages of the stargazer list (about a dozen requests). GitHub serves only the
first 40,000 stargazers that way, so for dates beyond that the count is taken from today's total,
walking back through the newest stars. Stars that were later removed cannot be seen.

ClickHouse's copy of GitHub events is not used: it has multi-year gaps in star events.

Needs STARS_TOKEN in .env: a classic personal access token with no scopes selected. Fine-grained
tokens cannot read stargazers of other people's repositories without write permission.

Resumable: results are cached per repository. Shares the GitHub token with the live refresh and
pauses at the same reserve as the history download.

  python -m faultline.evaluation.stars
"""

import argparse
import csv
import json
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation.history import _throttle
from faultline.evaluation.lists import CACHE, CUTOFFS, OUT

PATH = CACHE / "stars.jsonl"
PER_PAGE = 100
MAX_PAGE = 400
REPORT = CUTOFFS[5:]


def count_before(day: str, pages: int, page: Callable[[int], list[str]]) -> int | None:
    """Stars given before the ISO date, or None if the answer lies beyond the pages available.

    page(n) returns the starred-at times on page n (from 1), oldest first.
    """
    reachable = min(pages, MAX_PAGE)
    low, high = 1, reachable
    found = 0  # the last page whose first star is before the date
    while low <= high:
        middle = (low + high) // 2
        times = page(middle)
        if times and times[0] < day:
            found, low = middle, middle + 1
        else:
            high = middle - 1
    if not found:
        return 0
    inside = sum(t < day for t in page(found))
    if found == reachable and pages > MAX_PAGE and inside == len(page(found)):
        return None
    return (found - 1) * PER_PAGE + inside


def _newer_than(client: httpx.Client, repo: str, days: list[str]) -> dict[str, int]:
    """Stars given on or after each date, by walking back from the newest."""
    owner, name = repo.split("/")
    query = (
        "query($o:String!,$n:String!,$a:String){repository(owner:$o,name:$n){"
        "stargazers(first:100,after:$a,orderBy:{field:STARRED_AT,direction:DESC}){"
        "pageInfo{hasNextPage endCursor} edges{starredAt}}}}"
    )
    counts, after, oldest = dict.fromkeys(days, 0), None, min(days)
    while True:
        resp = client.post(
            "https://api.github.com/graphql",
            json={"query": query, "variables": {"o": owner, "n": name, "a": after}},
        )
        resp.raise_for_status()
        conn = resp.json()["data"]["repository"]["stargazers"]
        for edge in conn["edges"]:
            if edge["starredAt"] < oldest:
                return counts
            for d in days:
                counts[d] += edge["starredAt"] >= d
        if not conn["pageInfo"]["hasNextPage"]:
            return counts
        after = conn["pageInfo"]["endCursor"]


def repo_stars(client: httpx.Client, repo: str) -> dict[str, int] | None:
    """{cutoff: stars} for the reporting cutoffs, or None if the repository is gone."""
    resp = client.get(f"https://api.github.com/repos/{repo}")
    if resp.status_code in (404, 451):
        return None
    resp.raise_for_status()
    total = resp.json()["stargazers_count"]
    pages = -(-total // PER_PAGE)
    seen: dict[int, list[str]] = {}

    def page(n: int) -> list[str]:
        if n not in seen:
            got = client.get(
                f"https://api.github.com/repos/{repo}/stargazers",
                params={"per_page": PER_PAGE, "page": n},
                headers={"Accept": "application/vnd.github.star+json"},
            )
            got.raise_for_status()
            seen[n] = [s["starred_at"] for s in got.json()]
        return seen[n]

    out, beyond = {}, []
    for cutoff in REPORT:
        count = count_before(str(cutoff), pages, page)
        if count is None:
            beyond.append(str(cutoff))
        else:
            out[str(cutoff)] = count
    if beyond:
        newer = _newer_than(client, repo, beyond)
        out.update({d: total - newer[d] for d in beyond})
    return out


def load(path: Path = PATH) -> dict[str, dict[str, int] | None]:
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    return {r["repo"]: r["stars"] for r in rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", help="just print these repositories (for a test)")
    args = parser.parse_args()
    load_dotenv()
    with OUT.open(encoding="utf-8", newline="") as f:
        repos = sorted(
            {
                r["github_repo"]
                for r in csv.DictReader(f)
                if date.fromisoformat(r["cutoff"]) in REPORT
            }
        )
    done = load()
    todo = args.only or [r for r in repos if r not in done]
    with (
        httpx.Client(
            timeout=60,
            follow_redirects=True,
            headers={"Authorization": f"Bearer {token('STARS_TOKEN')}"},
            event_hooks={"response": [_throttle]},
        ) as client,
    ):
        PATH.parent.mkdir(parents=True, exist_ok=True)
        for n, repo in enumerate(todo, start=1):
            try:
                stars = repo_stars(client, repo)
            except (httpx.HTTPError, KeyError, TypeError) as exc:
                print(f"{repo}: failed ({type(exc).__name__}), will retry on the next run")
                continue
            if args.only:
                print(repo, stars)
                continue
            with PATH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps({"repo": repo, "stars": stars}) + "\n")
            if n % 100 == 0:
                print(f"{n} of {len(todo)} repositories", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
