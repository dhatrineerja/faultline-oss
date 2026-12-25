"""Backtest step 3: download the history of every repository in the nine historical lists.

For each repository this fetches pull requests and issues updated since October 2022, commits since
October 2022 and all releases back to then, with the same code and columns as the original
backfill. Files go to backtest/history/<table>/ in the private lake, separate from the tables the
live score reads.

Made to run in pieces. Progress is saved per repository (data first, then state), so a run that is
stopped or times out loses at most the repositories not yet saved. It shares a GitHub token with
the 30-minute refresh, so it pauses whenever the hourly allowance drops to RESERVE.
"""

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pyarrow as pa
import pyarrow.parquet as pq

from faultline.env import load_dotenv, token
from faultline.evaluation.fresh import sample
from faultline.evaluation.lists import OUT as LISTS
from faultline.ingestion.backfill import SCHEMAS, _login, backfill_repo
from faultline.lake.store import fetch, lake_dir, upload_batch
from faultline.sources.github_graphql import QUERY, _post

SINCE = "2022-10-01T00:00:00Z"
CAPS = {"prs": 1500, "issues": 1500, "commits": 900}  # pages; a repo past these is marked cut short
RELEASE_PAGES = 60
RESERVE = 2000  # GraphQL points always left for the live refresh
WORKERS = 3
FLUSH_EVERY = 25  # repositories per saved file
MAX_ATTEMPTS = 3
STATE_REL = "backtest/history_state.json"
FOLDER = "backtest/history"
# The unseen repositories that version 2 of the score is tested on (docs/rules/score-v2.md)
FRESH_STATE_REL = "backtest/fresh_state.json"
FRESH_FOLDER = "backtest/fresh"


def seconds_to_wait(headers: httpx.Headers, now: float) -> float:
    """How long to pause after a response, given GitHub's rate-limit headers."""
    remaining = headers.get("x-ratelimit-remaining")
    reset = headers.get("x-ratelimit-reset")
    if remaining is None or reset is None or int(remaining) > RESERVE:
        return 0
    return max(0, int(reset) - now) + 15


def _throttle(response: httpx.Response) -> None:
    wait = seconds_to_wait(response.headers, time.time())
    if wait:
        print(f"allowance at its reserve, waiting {wait / 60:.0f} min", file=sys.stderr, flush=True)
        time.sleep(wait)


def releases_since(client: httpx.Client, repo: str, since: str) -> list[dict]:
    owner, name = repo.split("/")
    body = (
        "releases(first:100, after:$after, orderBy:{field:CREATED_AT, direction:DESC})"
        "{pageInfo{hasNextPage endCursor} "
        "nodes{tagName createdAt publishedAt isPrerelease author{login}}}"
    )
    query = QUERY % {"extra_vars": ", $after:String", "body": body}
    rows, after = [], None
    for _ in range(RELEASE_PAGES):
        repository, _ = _post(client, query, {"owner": owner, "name": name, "after": after})
        if repository is None:
            break
        conn = repository["releases"]
        for n in conn["nodes"]:
            if n["createdAt"] < since:
                return rows
            rows.append(
                {
                    "tracked_repo": repo,
                    "tag_name": n["tagName"],
                    "published_at": n["publishedAt"],
                    "is_prerelease": n["isPrerelease"],
                    "author": _login(n["author"]),
                }
            )
        if not conn["pageInfo"]["hasNextPage"]:
            break
        after = conn["pageInfo"]["endCursor"]
    return rows


def fetch_repo(client: httpx.Client, repo: str) -> dict[str, list[dict]] | str:
    """All tables for one repository, or a short description of why it failed."""
    try:
        rows, _ = backfill_repo(client, repo, SINCE, CAPS)
        if rows["repos"]:
            rows["releases"] = releases_since(client, repo, SINCE)
        return rows
    except Exception as exc:  # noqa: BLE001 - one bad repository must not stop the run
        return f"{type(exc).__name__}: {str(exc)[:200]}"


def todo(repos: list[str], state: dict) -> list[str]:
    done = set(state["done"])
    return [r for r in repos if r not in done and state["failed"].get(r, 0) < MAX_ATTEMPTS]


def save(
    root: Path,
    state: dict,
    fetched: dict[str, dict],
    upload: bool,
    folder: str = FOLDER,
    state_rel: str = STATE_REL,
) -> None:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    items = []
    for table, schema in SCHEMAS.items():
        rows = [x for tables in fetched.values() for x in tables[table]]
        path = root / folder / table / f"part-{stamp}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), path, compression="zstd")
        items.append((path, path.relative_to(root).as_posix()))
    if upload:
        upload_batch(items, f"backtest history: {len(fetched)} repositories")
    state["done"] = sorted(set(state["done"]) | set(fetched))
    write_state(root, state, upload, state_rel)


def write_state(root: Path, state: dict, upload: bool, state_rel: str = STATE_REL) -> None:
    path = root / state_rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")
    if upload:
        upload_batch([(path, state_rel)], "backtest history: progress")


def run(
    root: Path, upload: bool, hours: float, only: list[str] | None, fresh: bool = False
) -> None:
    folder, state_rel = (FRESH_FOLDER, FRESH_STATE_REL) if fresh else (FOLDER, STATE_REL)
    if upload:
        fetch(state_rel, root)  # False on the first run
    path = root / state_rel
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    state.setdefault("done", [])
    state.setdefault("failed", {})
    if fresh:
        repos = sample()
    else:
        with LISTS.open(encoding="utf-8", newline="") as f:
            repos = sorted({row["github_repo"] for row in csv.DictReader(f)})
    remaining = only or todo(repos, state)
    print(f"{len(state['done'])} of {len(repos)} repositories done; {len(remaining)} to do")

    deadline = time.monotonic() + hours * 3600
    fetched: dict[str, dict] = {}
    with (
        httpx.Client(
            timeout=60,
            follow_redirects=True,
            headers={"Authorization": f"Bearer {token('GITHUB_TOKEN')}"},
            event_hooks={"response": [_throttle]},
        ) as client,
        ThreadPoolExecutor(WORKERS) as pool,
    ):
        for start in range(0, len(remaining), WORKERS):
            if time.monotonic() > deadline:
                print("time is up for this run; the next run continues")
                break
            batch = remaining[start : start + WORKERS]
            for repo, result in zip(
                batch, pool.map(lambda r: fetch_repo(client, r), batch), strict=True
            ):
                if isinstance(result, str):
                    state["failed"][repo] = state["failed"].get(repo, 0) + 1
                    print(f"{repo}: failed ({result})", flush=True)
                else:
                    fetched[repo] = result
            if len(fetched) >= FLUSH_EVERY:
                save(root, state, fetched, upload, folder, state_rel)
                print(f"saved; {len(state['done'])} of {len(repos)} done", flush=True)
                fetched = {}
    if fetched:
        save(root, state, fetched, upload, folder, state_rel)
    else:
        write_state(root, state, upload, state_rel)
    left = len(todo(repos, state))
    print(f"{len(state['done'])} of {len(repos)} done, {left} left")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upload", action="store_true", help="save to the private HF dataset")
    parser.add_argument("--hours", type=float, default=4.5, help="stop starting work after this")
    parser.add_argument("--only", nargs="+", help="just these repositories (for a test run)")
    parser.add_argument("--fresh", action="store_true", help="the unseen repositories instead")
    args = parser.parse_args()
    load_dotenv()
    run(lake_dir(), args.upload, args.hours, args.only, args.fresh)


if __name__ == "__main__":
    main()
