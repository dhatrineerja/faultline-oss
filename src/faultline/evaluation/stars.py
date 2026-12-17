"""Star counts for the "fewest stars" comparison in the backtest.

These are today's counts. Stars as of a past date cannot be obtained: GitHub no longer returns the
stargazer list of other people's repositories, and ClickHouse's copy of GitHub events has
multi-year gaps. Today's count includes stars given after each cutoff, so if anything it flatters
this baseline, which is the safe direction for a comparison against Faultline. The results table
says so.

Resumable: results are cached per repository.

  python -m faultline.evaluation.stars
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation.lists import CACHE, OUT

PATH = CACHE / "stars.jsonl"
BATCH = 50


def query_for(repos: list[str]) -> str:
    parts = []
    for i, repo in enumerate(repos):
        owner, name = repo.split("/")
        parts.append(
            f"r{i}: repository(owner:{json.dumps(owner)}, name:{json.dumps(name)})"
            "{stargazerCount}"
        )
    return "{" + " ".join(parts) + "}"


def parse(repos: list[str], body: dict) -> dict[str, int | None]:
    """{repo: stars}; None for a repository that no longer exists. Other errors raise."""
    errors = body.get("errors") or []
    if body.get("data") is None or any(e.get("type") != "NOT_FOUND" for e in errors):
        raise RuntimeError(f"GitHub GraphQL error: {str(errors)[:300]}")
    return {
        repo: (body["data"].get(f"r{i}") or {}).get("stargazerCount")
        for i, repo in enumerate(repos)
    }


def load(path: Path = PATH) -> dict[str, int | None]:
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    return {r["repo"]: r["stars"] for r in rows}


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    ).parse_args()
    load_dotenv()
    with OUT.open(encoding="utf-8", newline="") as f:
        repos = sorted({r["github_repo"] for r in csv.DictReader(f)})
    todo = [r for r in repos if r not in load()]
    headers = {"Authorization": f"Bearer {token('GITHUB_TOKEN')}"}
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=90, headers=headers) as client:
        for at in range(0, len(todo), BATCH):
            batch = todo[at : at + BATCH]
            resp = client.post("https://api.github.com/graphql", json={"query": query_for(batch)})
            resp.raise_for_status()
            found = parse(batch, resp.json())
            with PATH.open("a", encoding="utf-8", newline="\n") as f:
                for repo, stars in found.items():
                    f.write(json.dumps({"repo": repo, "stars": stars}) + "\n")
    have = load()
    print(
        f"{len(have)} of {len(repos)} repositories, {sum(v is None for v in have.values())} gone",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
