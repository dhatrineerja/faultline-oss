"""Backtest steps 5 and 6: compare the Faultline score with simple signals, then report.

At each cutoff every signal ranks the same at-risk packages from most to least worrying, and the
top 5% of each ranking is its warning list (definitions.md). Weights are tuned on the first five
cutoffs only and saved before the last four are opened; the headline numbers come from the last
four. Ties at the edge of a warning list get their expected share, so no signal gains or loses
from how ties happen to be ordered.

Needs data/backtest/labels.csv (evaluation/labels.py), one scores file per cutoff
(evaluation/scores.py) and the star counts (evaluation/stars.py). Writes data/backtest/results.md, results.json and tuned_weights.json.

  python -m faultline.evaluation.compare
"""

import argparse
import csv
import json
import random
import statistics
import sys
import tomllib
from collections.abc import Callable
from datetime import date
from pathlib import Path

import duckdb

from faultline.evaluation import stars as star_counts
from faultline.evaluation.labels import is_bot
from faultline.evaluation.lists import CUTOFFS
from faultline.sources.pypi_packages import CONFIG_DIR

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "data" / "backtest"
TUNE, REPORT = CUTOFFS[:5], CUTOFFS[5:]
BUDGET = 0.05
NEVER = float("-inf")  # risk of a package a signal cannot say anything about: never warned on
AT_RISK = {"healthy", "abandoned_archived", "abandoned_inactive", "abandoned_silent"}
COMPONENTS = {
    "maintainer_activity": "pct_maintainer_activity",
    "contributor_retention": "pct_contributor_retention",
    "responsiveness": "pct_responsiveness",
    "pr_flow": "pct_pr_flow",
    "release_recency": "pct_release_recency",
    "bus_factor": "pct_bus_factor",
}


def v1_weights() -> dict[str, float]:
    with (CONFIG_DIR / "score_v1.toml").open("rb") as f:
        return {k: float(v) for k, v in tomllib.load(f)["weights"].items()}


def health(row: dict, w: dict[str, float]) -> float | None:
    """The health score of one package under the given weights (same rule as the dbt models)."""
    if row["score"] is None:
        return None
    total = used = 0.0
    for name, column in COMPONENTS.items():
        if row[column] is not None:
            total += row[column] * w[name]
            used += w[name]
    if row["graph_terms_included"]:
        total += (100 - row["dependency_risk"]) * w["dependency_risk"]
        used += w["dependency_risk"]
    if row["open_advisories"]:
        used += w["open_vulnerabilities"]
    return total / used if used else None


def faultline_risk(w: dict[str, float]) -> Callable[[dict], float]:
    def risk(row: dict) -> float:
        value = health(row, w)
        return NEVER if value is None else -value

    return risk


def precision_at(risks: list[float], bad: list[bool], k: int) -> tuple[float, float]:
    """(precision, recall) of the k most worrying packages, ties at the edge shared evenly."""
    order = sorted(zip(risks, bad, strict=True), key=lambda x: -x[0])
    edge = order[k - 1][0]
    above = [b for r, b in order if r > edge]
    tied = [b for r, b in order if r == edge]
    hits = sum(above) + (k - len(above)) * sum(tied) / len(tied)
    return hits / k, hits / sum(bad) if sum(bad) else 0.0


def average_precision(risks: list[float], bad: list[bool]) -> float:
    """Area under the precision-recall curve, stepping once per distinct risk value."""
    positives = sum(bad)
    if not positives:
        return 0.0
    order = sorted(zip(risks, bad, strict=True), key=lambda x: -x[0])
    area = hits = seen = previous = 0.0
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and order[j][0] == order[i][0]:
            hits += order[j][1]
            seen += 1
            j += 1
        area += (hits - previous) / positives * (hits / seen)
        previous = hits
        i = j
    return area


def measure(rows: list[dict], risk: Callable[[dict], float]) -> dict:
    risks = [risk(r) for r in rows]
    bad = [r["abandoned"] for r in rows]
    k = max(1, round(BUDGET * len(rows)))
    precision, recall = precision_at(risks, bad, k)
    return {
        "warned": k,
        "precision": precision,
        "recall": recall,
        "pr_auc": average_precision(risks, bad),
    }


def tune(training: list[list[dict]], tries: int = 1500, seed: int = 7) -> dict[str, float]:
    """The weights with the best mean PR-AUC on the training cutoffs. v1 is the first candidate."""
    start = v1_weights()
    rng = random.Random(seed)

    def fitness(w: dict[str, float]) -> float:
        return statistics.mean(
            average_precision([faultline_risk(w)(r) for r in rows], [r["abandoned"] for r in rows])
            for rows in training
        )

    best, best_value = start, fitness(start)
    for _ in range(tries):
        raw = {k: v * rng.uniform(0.25, 2.5) for k, v in start.items()}
        scale = 100 / sum(raw.values())
        candidate = {k: round(v * scale, 1) for k, v in raw.items()}
        value = fitness(candidate)
        if value > best_value:
            best, best_value = candidate, value
    return best


def last_commit_days(cutoff: date) -> dict[str, int]:
    """Days from each repository's last commit by a person to the cutoff, from the snapshot."""
    folder = WORK / "snapshots" / str(cutoff) / "lake" / "backfill" / "commits"
    with (ROOT / "transform" / "seeds" / "bots.csv").open(encoding="utf-8", newline="") as f:
        bots = {row["name"].lower() for row in csv.DictReader(f)}
    rows = duckdb.sql(
        "select tracked_repo, coalesce(author_login, author_name, ''), max(committed_at) "
        f"from read_parquet('{folder.as_posix()}/**/*.parquet') group by 1, 2"
    ).fetchall()
    last: dict[str, date] = {}
    for repo, author, at in rows:
        if not is_bot(author, bots):
            day = date.fromisoformat(at[:10])
            last[repo] = max(last.get(repo, day), day)
    return {repo: (cutoff - day).days for repo, day in last.items()}


def load(cutoff: date, labels: dict, stars: dict) -> list[dict]:
    """The at-risk packages of one cutoff with their label and every signal's raw value."""
    path = WORK / "scores" / f"{cutoff}.csv"
    with duckdb.connect() as con:
        cursor = con.execute(f"select * from read_csv('{path.as_posix()}')")
        columns = [d[0] for d in cursor.description]
        scored = {r[0]: dict(zip(columns, r, strict=True)) for r in cursor.fetchall()}
    commits = last_commit_days(cutoff)
    rows = []
    for (day, package), (repo, label) in labels.items():
        if day != str(cutoff) or label not in AT_RISK:
            continue
        if package not in scored:
            raise SystemExit(f"{cutoff}: {package} has a label but no score row; rerun scores")
        row = scored[package]
        row.update(
            repo=repo,
            label=label,
            abandoned=label != "healthy",
            commit_days=commits.get(repo),
            stars=stars.get(repo),
        )
        rows.append(row)
    return rows


def signals(tuned: dict[str, float]) -> dict[str, Callable[[dict], float]]:
    v1 = v1_weights()

    def release(row: dict) -> float:
        value = row["release_recency_days"]
        return NEVER if value is None else value

    return {
        "Faultline (v1, as published)": faultline_risk(v1),
        "Faultline (tuned weights)": faultline_risk(tuned),
        "Faultline v1 without dependency risk": faultline_risk({**v1, "dependency_risk": 0}),
        "Faultline v1 without vulnerabilities": faultline_risk({**v1, "open_vulnerabilities": 0}),
        "Time since last commit": lambda r: NEVER if r["commit_days"] is None else r["commit_days"],
        "Time since last release": release,
        "Fewest stars (today's count)": lambda r: NEVER if r["stars"] is None else -r["stars"],
    }


def report(by_cutoff: dict[date, list[dict]], tuned: dict[str, float]) -> dict:
    out: dict = {"cutoffs": {}, "mean": {}}
    for cutoff, rows in by_cutoff.items():
        out["cutoffs"][str(cutoff)] = {
            "at_risk": len(rows),
            "abandoned": sum(r["abandoned"] for r in rows),
            "scored": sum(r["score"] is not None for r in rows),
            "signals": {name: measure(rows, f) for name, f in signals(tuned).items()},
        }
    if not any(r["stars"] is not None for rows in by_cutoff.values() for r in rows):
        for c in out["cutoffs"].values():
            del c["signals"]["Fewest stars (today's count)"]
    for name in next(iter(out["cutoffs"].values()))["signals"]:
        each = [c["signals"][name] for c in out["cutoffs"].values()]
        out["mean"][name] = {
            m: statistics.mean(e[m] for e in each) for m in ("precision", "recall", "pr_auc")
        }
    out["base_rate"] = statistics.mean(
        c["abandoned"] / c["at_risk"] for c in out["cutoffs"].values()
    )
    return out


def markdown(result: dict, tuned: dict[str, float]) -> str:
    cutoffs = list(result["cutoffs"])
    lines = [
        "# Faultline backtest results",
        "",
        f"Reported on {len(cutoffs)} cutoffs, {cutoffs[0]} to {cutoffs[-1]}. "
        + "Weights were tuned on the five earlier cutoffs only. "
        + "Each signal warns about its most worrying 5% of packages.",
        "",
        f"A random warning list would be right {result['base_rate']:.1%} of the time.",
        "",
        "| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |",
        "| --- | --- | --- | --- |",
    ]
    for name, m in result["mean"].items():
        lines.append(f"| {name} | {m['precision']:.1%} | {m['recall']:.1%} | {m['pr_auc']:.3f} |")
    lines += ["", "## Each cutoff, warnings that were right", ""]
    lines.append("| Signal | " + " | ".join(cutoffs) + " |")
    lines.append("| --- |" + " --- |" * len(cutoffs))
    for name in result["mean"]:
        cells = [f"{result['cutoffs'][c]['signals'][name]['precision']:.1%}" for c in cutoffs]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += ["", "## Tuned weights", "", "| Part | v1 | Tuned |", "| --- | --- | --- |"]
    for part, value in v1_weights().items():
        lines.append(f"| {part} | {value:g} | {tuned[part]:g} |")
    lines += [
        "",
        "Cutoffs are a quarter apart with 12-month outcome windows, so they overlap and are not "
        + "independent samples. Known limits are listed in docs/rules/backtest-plan.md.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    ).parse_args()
    missing = [str(c) for c in CUTOFFS if not (WORK / "scores" / f"{c}.csv").exists()]
    if missing:
        raise SystemExit(f"no scores yet for {', '.join(missing)}; run evaluation.scores first")
    with (WORK / "labels.csv").open(encoding="utf-8", newline="") as f:
        labels = {
            (r["cutoff"], r["package"]): (r["github_repo"], r["label"]) for r in csv.DictReader(f)
        }
    stars = star_counts.load()
    if not stars:
        print("no star counts yet (evaluation.stars); leaving the stars row out", file=sys.stderr)

    print("tuning on the first five cutoffs", file=sys.stderr)
    tuned = tune([load(c, labels, stars) for c in TUNE])
    (WORK / "tuned_weights.json").write_text(json.dumps(tuned, indent=2), encoding="utf-8")
    print("weights saved; opening the last four cutoffs", file=sys.stderr)

    result = report({c: load(c, labels, stars) for c in REPORT}, tuned)
    (WORK / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    text = markdown(result, tuned)
    (WORK / "results.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
