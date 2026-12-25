"""Version 2 of the score: how it was chosen. The rules are in docs/rules/score-v2.md.

Uses only the backtest's five tuning dates; the four reporting dates are never opened here.

  python -m faultline.evaluation.v2        prints the evidence and writes docs/evidence/score-v2-choice.json
"""

import bisect
import csv
import itertools
import json
import statistics
from collections.abc import Callable, Iterable
from datetime import date

import duckdb

from faultline.evaluation import stars as star_counts
from faultline.evaluation.compare import (
    NEVER,
    ROOT,
    TUNE,
    V1,
    WORK,
    alive,
    faultline_risk,
    last_commit_days,
    load,
    measure,
    uncertainty,
    v1_weights,
)

OUT = ROOT / "docs" / "evidence" / "score-v2-choice.json"
PARTS = {
    "last commit": "pct_last_commit",
    "last release": "pct_release_recency",
    "maintainer activity": "pct_maintainer_activity",
    "contributor retention": "pct_contributor_retention",
    "responsiveness": "pct_responsiveness",
    "PR flow": "pct_pr_flow",
    "bus factor": "pct_bus_factor",
}
CHOSEN = ("last commit", "last release")


def recency_rank(days: dict[str, float | None]) -> dict[str, float | None]:
    """0 for the longest ago to 100 for the most recent, the same as percent_rank in the models."""
    known = sorted(-d for d in days.values() if d is not None)
    top = max(len(known) - 1, 1)
    return {
        k: None if d is None else 100 * bisect.bisect_left(known, -d) / top for k, d in days.items()
    }


def average(row: dict, columns: Iterable[str]) -> float | None:
    """The plain average of the parts that are known."""
    known = [row[c] for c in columns if row[c] is not None]
    return sum(known) / len(known) if known else None


def risk_of(parts: Iterable[str]) -> Callable[[dict], float]:
    columns = [PARTS[p] for p in parts]

    def risk(row: dict) -> float:
        value = average(row, columns)
        return NEVER if value is None else -value

    return risk


def commit_ranks(cutoff: date) -> dict[str, float | None]:
    """Last-commit rank among every repository in that date's list, not only the at-risk ones."""
    with duckdb.connect() as con:
        repos = con.execute(
            f"select distinct repo from read_csv('{(WORK / 'scores' / f'{cutoff}.csv').as_posix()}')"
        ).fetchall()
    days = last_commit_days(cutoff)
    return recency_rank({r: days.get(r) for (r,) in repos})


def tuning_data() -> dict[date, list[dict]]:
    with (WORK / "labels.csv").open(encoding="utf-8", newline="") as f:
        labels = {
            (r["cutoff"], r["package"]): (r["github_repo"], r["label"]) for r in csv.DictReader(f)
        }
    stars = star_counts.load()
    out = {}
    for cutoff in TUNE:
        ranks = commit_ranks(cutoff)
        out[cutoff] = load(cutoff, labels, stars, {})
        for row in out[cutoff]:
            row["pct_last_commit"] = ranks.get(row["repo"])
    return out


def summary(data: dict[date, list[dict]], risk: Callable[[dict], float]) -> dict:
    whole = [measure(rows, risk) for rows in data.values()]
    active = [measure([r for r in rows if alive(r)], risk) for rows in data.values()]
    return {
        "right": round(statistics.mean(m["precision"] for m in whole), 4),
        "pr_auc": round(statistics.mean(m["pr_auc"] for m in whole), 4),
        "right_active": round(statistics.mean(m["precision"] for m in active), 4),
        "unknown": round(
            statistics.mean(
                sum(risk(r) == NEVER for r in rows) / len(rows) for rows in data.values()
            ),
            4,
        ),
    }


def evidence(data: dict[date, list[dict]], resamples: int = 1000) -> dict:
    v1 = v1_weights()
    sets = [s for n in range(1, len(PARTS) + 1) for s in itertools.combinations(PARTS, n)]
    tried = {" + ".join(s): summary(data, risk_of(s)) for s in sets}
    order = sorted(tried, key=lambda s: -tried[s]["pr_auc"])

    def dependency(row: dict) -> float:
        return NEVER if row["dependency_risk"] is None else row["dependency_risk"]

    def share(keep: Callable[[dict], bool]) -> float:
        kept = [[r for r in rows if keep(r)] for rows in data.values()]
        return round(statistics.mean(sum(r["abandoned"] for r in k) / len(k) for k in kept), 4)

    named = {
        V1: faultline_risk(v1),
        "chosen": risk_of(CHOSEN),
        "last commit": risk_of(["last commit"]),
    }
    return {
        "dates": [str(c) for c in data],
        "random": share(lambda r: True),
        "random_active": share(alive),
        "v1": summary(data, faultline_risk(v1)),
        "v1_without": {k: summary(data, faultline_risk({**v1, k: 0})) for k in v1},
        "one_part_alone": {
            **{p: tried[p] for p in PARTS},
            "dependency risk": summary(data, dependency),
        },
        "combinations_tried": len(sets),
        "best": {s: tried[s] for s in order[:8]},
        "all_seven": tried[" + ".join(PARTS)],
        "intervals": uncertainty(data, named, resamples),
    }


def main() -> None:
    result = evidence(tuning_data())
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
