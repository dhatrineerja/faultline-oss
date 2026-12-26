"""The test of score version 2 on packages the backtest never used (docs/rules/score-v2.md).

  python -m faultline.evaluation.fresh_test collect   labels and last commits (resumable)
  python -m faultline.evaluation.fresh_test a         v2 against chance and the simple signals
  python -m faultline.evaluation.fresh_test b         v2 against v1, on the 900 sampled repositories

Test B needs the history from `python -m faultline.evaluation.history --fresh`. The results go to
docs/evidence/score-v2-test-a.json and score-v2-test-b.json.
"""

import argparse
import csv
import json
import shutil
import statistics
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import duckdb
import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation import compare, pypi_history, scores
from faultline.evaluation import labels as labelling
from faultline.evaluation.compare import AT_RISK, NEVER, ROOT, V1, WORK, alive, measure
from faultline.evaluation.fresh import FRESH, REPORT, sample
from faultline.evaluation.history import FRESH_FOLDER, FRESH_STATE_REL
from faultline.evaluation.lists import CACHE, OUT
from faultline.evaluation.v2 import average, recency_rank
from faultline.lake.store import lake_dir

LABELS = WORK / "fresh_labels.csv"
COMMITS = CACHE / "fresh_commits.jsonl"
EVIDENCE = ROOT / "docs" / "evidence"
V2 = "Faultline v2"
COMMIT = "Time since last commit"
RELEASE = "Time since last release"


def bots() -> set[str]:
    with (ROOT / "transform" / "seeds" / "bots.csv").open(encoding="utf-8", newline="") as f:
        return {row["name"].lower() for row in csv.DictReader(f)}


def fresh_rows() -> list[dict]:
    with FRESH.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def commit_query(repo: str, first: int, cutoffs: list[date]) -> str:
    owner, name = repo.split("/")
    parts = " ".join(
        f'c{c.year}{c.month:02}: history(first:{first}, until:"{c}T00:00:00Z"){{ '
        "nodes{ committedDate author{ name user{login} } } }"
        for c in cutoffs
    )
    return (
        f"{{ repository(owner:{json.dumps(owner)}, name:{json.dumps(name)}){{ "
        "defaultBranchRef{ target{ ... on Commit{ " + parts + " } } } } }"
    )


def newest_by_person(nodes: list[dict], robots: set[str], cutoff: date) -> str | None:
    """The day of the newest commit by a person before the cutoff."""
    days = [
        n["committedDate"][:10]
        for n in nodes
        if n["committedDate"][:10] < str(cutoff) and labelling.has_human({"nodes": [n]}, robots)
    ]
    return max(days) if days else None


def last_commits(client: httpx.Client, repo: str, robots: set[str]) -> dict | None:
    """The last commit by a person before each date. None = GitHub could not be asked."""
    out: dict[str, str | None] = {}
    left = list(REPORT)
    for first in (20, 100):  # the newest 20 are nearly always enough; bots can fill them
        doc = labelling._post(client, commit_query(repo, first, left))
        if not doc:
            return None
        node = doc["data"].get("repository")
        if node is None:
            if any(e.get("type") == "NOT_FOUND" for e in doc.get("errors") or []):
                return {"repo": repo, "last": {}}
            return None
        target = ((node.get("defaultBranchRef") or {}).get("target")) or {}
        for c in left:
            nodes = (target.get(f"c{c.year}{c.month:02}") or {}).get("nodes") or []
            out[str(c)] = newest_by_person(nodes, robots, c)
        left = [c for c in left if out[str(c)] is None]
        if not left:
            break
    return {"repo": repo, "last": out}


def read_commits() -> dict[str, dict]:
    if not COMMITS.exists():
        return {}
    rows = (json.loads(line) for line in COMMITS.read_text(encoding="utf-8").splitlines())
    return {r["repo"]: r["last"] for r in rows}


def collect() -> None:
    """Each repository's activity by quarter, for the labels, and its last commits, for the
    signals. Saved one by one, so a stopped run continues where it was."""
    rows = fresh_rows()
    repos = sorted({r["github_repo"] for r in rows})
    robots = bots()
    have = {
        json.loads(line)["repo"]
        for line in labelling.ACTIVITY.read_text(encoding="utf-8").splitlines()
    }
    activity_left = [r for r in repos if r not in have]
    commits_left = [r for r in repos if r not in read_commits()]
    headers = {"Authorization": f"Bearer {token('GITHUB_TOKEN')}"}

    def fill(path: Path, todo: list[str], ask: Callable[[str], dict | None]) -> int:
        failed = 0
        with ThreadPoolExecutor(4) as pool, path.open("a", encoding="utf-8", newline="\n") as f:
            for n, row in enumerate(pool.map(ask, todo), start=1):
                if row is None:
                    failed += 1
                    continue
                f.write(json.dumps(row) + "\n")
                if n % 100 == 0:
                    f.flush()
                    print(f"{path.name}: {n} of {len(todo)}", file=sys.stderr, flush=True)
        return failed

    with httpx.Client(timeout=90, headers=headers) as client:
        failed = fill(
            labelling.ACTIVITY,
            activity_left,
            lambda r: labelling.fetch_activity(client, r, robots),
        )
        failed += fill(COMMITS, commits_left, lambda r: last_commits(client, r, robots))
    if failed:
        raise SystemExit(f"{failed} answers missing; run again")

    releases = labelling.load_releases(rows)
    activity = labelling.load_activity(repos)
    with LABELS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["cutoff", "package", "github_repo", "label"])
        for r in rows:
            a = activity[r["github_repo"]]
            result = labelling.label(
                date.fromisoformat(r["cutoff"]),
                releases.get(r["package"], []),
                a["found"],
                date.fromisoformat(a["archived"]) if a["archived"] else None,
                {date.fromisoformat(q) for q in a["active"]},
            )
            writer.writerow([r["cutoff"], r["package"], r["github_repo"], result])
    print(f"{len(rows)} labels written", file=sys.stderr)


def release_age(history: list[list], cutoff: date) -> int | None:
    days = [at[:10] for _, at, yanked in history if not yanked and at[:10] < str(cutoff)]
    return (cutoff - date.fromisoformat(max(days))).days if days else None


def read_labels(cutoff: date) -> dict[str, tuple[str, str]]:
    with LABELS.open(encoding="utf-8", newline="") as f:
        return {
            r["package"]: (r["github_repo"], r["label"])
            for r in csv.DictReader(f)
            if r["cutoff"] == str(cutoff)
        }


def old_list(cutoff: date) -> list[dict]:
    """The backtest's own packages for that date: only for the ranks, never for the result."""
    path = WORK / "scores" / f"{cutoff}.csv"
    with duckdb.connect() as con:
        found = con.execute(
            f"select package, repo, release_recency_days from read_csv('{path.as_posix()}')"
        ).fetchall()
    commits = compare.last_commit_days(cutoff)
    return [
        {"package": p, "repo": r, "release_recency_days": d, "commit_days": commits.get(r)}
        for p, r, d in found
    ]


def add_v2(rows: list[dict]) -> None:
    commit = recency_rank({r["repo"]: r["commit_days"] for r in rows})
    release = recency_rank({r["package"]: r["release_recency_days"] for r in rows})
    for r in rows:
        pair = {"commit": commit[r["repo"]], "release": release[r["package"]]}
        r["v2"] = average(pair, ("commit", "release"))


def fresh_at(cutoff: date) -> list[dict]:
    """The unseen packages of one date that were not already abandoned, with v2 and its parts."""
    history = pypi_history.load_releases(sorted({r["package"] for r in fresh_rows()}))
    commits = read_commits()
    new = []
    for package, (repo, label) in read_labels(cutoff).items():
        last = commits[repo].get(str(cutoff))
        new.append(
            {
                "package": package,
                "repo": repo,
                "label": label,
                "abandoned": label != "healthy",
                "commit_days": (cutoff - date.fromisoformat(last)).days if last else None,
                "release_recency_days": release_age(history[package], cutoff),
            }
        )
    add_v2(old_list(cutoff) + new)
    return [r for r in new if r["label"] in AT_RISK]


def older_first(column: str) -> Callable[[dict], float]:
    return lambda r: NEVER if r[column] is None else r[column]


SIGNALS: dict[str, Callable[[dict], float]] = {
    V2: lambda r: NEVER if r["v2"] is None else -r["v2"],
    COMMIT: older_first("commit_days"),
    RELEASE: older_first("release_recency_days"),
    # every package looks the same, so ties are shared evenly: exactly what chance gives
    "Random list": lambda r: 0.0,
}


def means(data: dict[date, list[dict]], named: dict[str, Callable[[dict], float]]) -> dict:
    out = {}
    for name, f in named.items():
        each = [measure(rows, f) for rows in data.values()]
        out[name] = {
            m: round(statistics.mean(e[m] for e in each), 4)
            for m in ("precision", "recall", "pr_auc")
        }
    return out


def against(
    data: dict[date, list[dict]], named: dict[str, Callable[[dict], float]], resamples: int
) -> dict:
    """v2 minus every other signal. compare.uncertainty measures "the first one" as V1, so v2
    takes that place here."""
    renamed = {(V1 if n == V2 else n): f for n, f in named.items()}
    raw = compare.uncertainty(data, renamed, resamples)
    return {
        "precision": {(V2 if n == V1 else n): u["precision"] for n, u in raw.items()},
        "v2_minus": {
            ("Faultline v1" if n == "old" else n): u["v1_minus_precision"]
            for n, u in raw.items()
            if n != V1
        },
    }


def report(
    data: dict[date, list[dict]], named: dict[str, Callable[[dict], float]], resamples: int = 2000
) -> dict:
    active = {c: [r for r in rows if alive(r)] for c, rows in data.items()}
    return {
        "dates": {
            str(c): {"packages": len(rows), "abandoned": sum(r["abandoned"] for r in rows)}
            for c, rows in data.items()
        },
        "repositories": len({r["repo"] for rows in data.values() for r in rows}),
        "signals": means(data, named),
        "each_date": {
            str(c): {n: round(measure(rows, f)["precision"], 4) for n, f in named.items()}
            for c, rows in data.items()
        },
        "intervals": against(data, named, resamples),
        "looked_active": {
            "packages": sum(len(rows) for rows in active.values()),
            "abandoned": sum(r["abandoned"] for rows in active.values() for r in rows),
            "signals": means(active, named),
            "intervals": against(active, named, resamples),
        },
        "scoring_60_or_more": {
            name: above(data, column) for name, column in (("v2", "v2"), ("v1", "score"))
        },
    }


def above(data: dict[date, list[dict]], column: str) -> dict | None:
    rows = [r for part in data.values() for r in part]
    if column not in rows[0]:
        return None
    high = [r for r in rows if r[column] is not None and r[column] >= 60]
    return {
        "package_dates": len(high),
        "abandoned": round(sum(r["abandoned"] for r in high) / len(high), 4) if high else None,
        "all_abandoned": round(sum(r["abandoned"] for r in rows) / len(rows), 4),
    }


def write(name: str, result: dict) -> None:
    path = EVIDENCE / name
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


def test_b() -> None:
    lake = lake_dir().resolve()
    done = set(json.loads((lake / FRESH_STATE_REL).read_text(encoding="utf-8"))["done"])
    chosen = set(sample()) & done
    both = WORK / "fresh_history"  # one folder with the histories of both lists
    if both.exists():
        shutil.rmtree(both)
    for source in (lake / "backtest" / "history", lake / FRESH_FOLDER):
        for path in source.glob("*/*.parquet"):
            target = both / path.parent.name / f"{source.name}-{path.name}"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    def score(cutoff: date) -> None:
        packages = scores.listed(OUT, cutoff) + scores.listed(FRESH, cutoff, chosen)
        scores.score_cutoff(cutoff, both, packages, WORK / "fresh_snapshots", WORK / "fresh_scores")

    for cutoff in REPORT:
        score(cutoff)

    data = {}
    for cutoff in REPORT:
        path = WORK / "fresh_scores" / f"{cutoff}.csv"
        with duckdb.connect() as con:
            cursor = con.execute(f"select * from read_csv('{path.as_posix()}')")
            columns = [d[0] for d in cursor.description]
            v1 = {r[0]: dict(zip(columns, r, strict=True)) for r in cursor.fetchall()}
        rows = [r for r in fresh_at(cutoff) if r["repo"] in chosen]
        data[cutoff] = [{**v1[r["package"]], **r} for r in rows]
    named = {
        V2: SIGNALS[V2],
        "old": compare.faultline_risk(compare.v1_weights()),
        **{n: SIGNALS[n] for n in (COMMIT, RELEASE, "Random list")},
    }
    write("score-v2-test-b.json", {"sampled": len(chosen), **report(data, named)})


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("step", choices=["collect", "a", "b"])
    step = parser.parse_args().step
    load_dotenv()
    if step == "collect":
        collect()
    elif step == "a":
        write("score-v2-test-a.json", report({c: fresh_at(c) for c in REPORT}, SIGNALS))
    else:
        test_b()


if __name__ == "__main__":
    main()
