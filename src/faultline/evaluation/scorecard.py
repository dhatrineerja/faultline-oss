"""OpenSSF Scorecard scores as of a past date, for the Scorecard comparison in the backtest.

Scorecard's API returns a past scan when asked for the commit that was scanned. For each at-risk
package at each reporting cutoff we list the repository's newest commits before the cutoff and take
the first one that has a scan. A scan only counts if it was run before the cutoff: today's score
would give the answer away (one of the checks is "Maintained"), and old commits are sometimes
scanned days or weeks later. Coverage is partial, and the results say how partial.

Resumable: one cached answer per repository and cutoff.

  python -m faultline.evaluation.scorecard
"""

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation.labels import LABELS
from faultline.evaluation.lists import CACHE, CUTOFFS

PATH = CACHE / "scorecard.jsonl"
API = "https://api.securityscorecards.dev/projects/github.com"
COMMITS_TO_TRY = 15
AT_RISK = {"healthy", "abandoned_archived", "abandoned_inactive", "abandoned_silent"}


class Unavailable(Exception):
    """The answer could not be obtained right now; nothing is cached, so a rerun asks again."""


def _get(client: httpx.Client, url: str, **kwargs) -> httpx.Response:
    for attempt in range(5):
        try:
            resp = client.get(url, **kwargs)
        except httpx.HTTPError:
            time.sleep(2 ** (attempt + 1))
            continue
        if resp.status_code in (403, 429) and resp.headers.get("x-ratelimit-remaining") == "0":
            wait = int(resp.headers["x-ratelimit-reset"]) - time.time()
            print(f"GitHub allowance used up, waiting {wait / 60:.0f} min", file=sys.stderr)
            time.sleep(max(wait, 0) + 5)
            continue
        if resp.status_code in (403, 429) or resp.status_code >= 500:
            time.sleep(2 ** (attempt + 1))
            continue
        return resp
    raise Unavailable(url)


def usable(body: dict, cutoff: date) -> tuple[float, str] | None:
    """(score, scan day) if this scan existed before the cutoff and produced a score."""
    day = str(body.get("date") or "")[:10]
    score = body.get("score")
    if not day or day >= str(cutoff) or score is None or score < 0:
        return None
    return float(score), day


def score_at(
    github: httpx.Client, scorecard: httpx.Client, repo: str, cutoff: date
) -> tuple[float, str] | None:
    resp = _get(
        github,
        f"https://api.github.com/repos/{repo}/commits",
        params={"until": f"{cutoff}T00:00:00Z", "per_page": COMMITS_TO_TRY},
    )
    if resp.status_code in (404, 409, 451):  # gone, empty, or taken down
        return None
    if resp.status_code != 200:
        raise Unavailable(f"{repo}: {resp.status_code}")
    for commit in resp.json():
        scan = _get(scorecard, f"{API}/{repo}", params={"commit": commit["sha"]})
        if scan.status_code == 200:
            found = usable(scan.json(), cutoff)
            if found:
                return found
    return None


def load(path: Path = PATH) -> dict[tuple[str, str], float | None]:
    """{(cutoff, repo): score}; None means asked, and no scan from before the cutoff was found."""
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    return {(r["cutoff"], r["repo"]): r["score"] for r in rows}


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    ).parse_args()
    load_dotenv()
    reporting = {str(c) for c in CUTOFFS[5:]}
    with LABELS.open(encoding="utf-8", newline="") as f:
        wanted = {
            (r["cutoff"], r["github_repo"])
            for r in csv.DictReader(f)
            if r["cutoff"] in reporting and r["label"] in AT_RISK
        }
    todo = sorted(wanted - load().keys())
    headers = {"Authorization": f"Bearer {token('GITHUB_TOKEN')}"}
    failed = 0
    with (
        httpx.Client(timeout=60, headers=headers, follow_redirects=True) as github,
        httpx.Client(timeout=60) as scorecard,
        ThreadPoolExecutor(max_workers=6) as pool,
        PATH.open("a", encoding="utf-8", newline="\n") as out,
    ):

        def one(item: tuple[str, str]):
            try:
                return item, score_at(github, scorecard, item[1], date.fromisoformat(item[0]))
            except Unavailable:
                return item, Unavailable

        for n, ((cutoff, repo), found) in enumerate(pool.map(one, todo), start=1):
            if found is Unavailable:
                failed += 1
                continue
            score, day = found or (None, None)
            row = {"cutoff": cutoff, "repo": repo, "score": score, "scanned": day}
            out.write(json.dumps(row) + "\n")
            out.flush()
            if n % 200 == 0:
                print(f"{n} of {len(todo)}", file=sys.stderr)
    have = load()
    found_count = sum(have.get(k) is not None for k in wanted)
    print(f"{found_count} of {len(wanted)} have a scan from before the cutoff; {failed} to retry")


if __name__ == "__main__":
    main()
