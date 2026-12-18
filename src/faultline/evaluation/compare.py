"""Backtest steps 5 and 6: compare the Faultline score with simple signals, then report.

At each cutoff every signal ranks the same at-risk packages from most to least worrying, and the
top 5% of each ranking is its warning list (definitions.md). Weights are tuned on the first five
cutoffs only and saved before the last four are opened; the headline numbers come from the last
four. Ties at the edge of a warning list get their expected share, so no signal gains or loses
from how ties happen to be ordered.

Needs data/backtest/labels.csv (evaluation/labels.py), one scores file per cutoff
(evaluation/scores.py), the star counts (evaluation/stars.py) and the past OpenSSF Scorecard scores
(evaluation/scorecard.py). Writes data/backtest/results.md, results.json and tuned_weights.json.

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
from datetime import date, timedelta
from pathlib import Path

import duckdb

from faultline.evaluation import pypi_history, scorecard
from faultline.evaluation import stars as star_counts
from faultline.evaluation.labels import ACTIVITY, is_bot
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


def lead_time(by_cutoff: dict[date, list[dict]], risk: Callable[[dict], float]) -> dict:
    """How far ahead the correct warnings came: for each abandoned package on at least one warning
    list, the time from the first cutoff that warned about it to the day it was abandoned. Ties at
    the edge of a list are broken by package name, for this figure only."""
    first: dict[str, int] = {}
    for cutoff, rows in sorted(by_cutoff.items()):
        k = max(1, round(BUDGET * len(rows)))
        for r in sorted(rows, key=lambda r: (-risk(r), r["package"]))[:k]:
            if r["abandoned"] and r["event"] and risk(r) != NEVER:
                first.setdefault(r["package"], (r["event"] - cutoff).days)
    months = [days / 30.44 for days in first.values()]
    return {"packages": len(months), "median_months": statistics.median(months) if months else None}


def abandoned_on(
    label: str,
    cutoff: date,
    archived: date | None,
    inactive: date | None,
    quiet_days: list[int | None],
) -> date | None:
    """The day a package counts as abandoned: its archive date, its first Inactive release, or
    12 months after its last release or commit."""
    if label == "abandoned_archived":
        return archived
    if label == "abandoned_inactive":
        return inactive
    known = [d for d in quiet_days if d is not None]
    if label == "abandoned_silent" and known:
        return max(cutoff, cutoff - timedelta(days=min(known)) + timedelta(days=365))
    return None


def archive_dates() -> dict[str, date]:
    rows = (json.loads(line) for line in ACTIVITY.read_text(encoding="utf-8").splitlines())
    return {r["repo"]: date.fromisoformat(r["archived"]) for r in rows if r["archived"]}


def inactive_dates(cutoff: date, packages: list[str]) -> dict[str, date]:
    """The first release marked Inactive on or after the cutoff, for the few packages that have one."""
    if not packages:
        return {}
    end = str(cutoff.replace(year=cutoff.year + 1))
    history = pypi_history.load_releases(sorted(packages))
    inside = {
        p: sorted((at[:10], v) for v, at, _ in history[p] if str(cutoff) <= at[:10] < end)
        for p in packages
    }
    meta = pypi_history.version_meta({(p, v) for p, rs in inside.items() for _, v in rs})
    out = {}
    for p, rs in inside.items():
        for day, v in rs:
            if (meta.get(f"{p}=={v}") or {}).get("inactive"):
                out[p] = date.fromisoformat(day)
                break
    return out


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


def load(cutoff: date, labels: dict, stars: dict, scans: dict) -> list[dict]:
    """The at-risk packages of one cutoff with their label and every signal's raw value."""
    path = WORK / "scores" / f"{cutoff}.csv"
    with duckdb.connect() as con:
        cursor = con.execute(f"select * from read_csv('{path.as_posix()}')")
        columns = [d[0] for d in cursor.description]
        scored = {r[0]: dict(zip(columns, r, strict=True)) for r in cursor.fetchall()}
    commits = last_commit_days(cutoff)
    archived = archive_dates()
    inactive = inactive_dates(
        cutoff,
        [
            p
            for (d, p), (_, lab) in labels.items()
            if d == str(cutoff) and lab == "abandoned_inactive"
        ],
    )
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
            scorecard=scans.get((str(cutoff), repo)),
            package=package,
            event=abandoned_on(
                label,
                cutoff,
                archived.get(repo),
                inactive.get(package),
                [commits.get(repo), row["release_recency_days"]],
            ),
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


def recommended(row: dict) -> bool:
    """Would the search page have recommended this package: a health score of 60 or more and none
    of its cautions (dormant, no release in two years, an unfixed advisory)."""
    return (
        row["score"] is not None
        and row["score"] >= 60
        and row["status"] != "dormant"
        and (row["release_recency_days"] is None or row["release_recency_days"] <= 730)
        and not row["open_advisories"]
    )


def recommendation_check(by_cutoff: dict[date, list[dict]]) -> dict:
    """The second backtest: how often recommended packages were abandoned in the next 12 months,
    next to all packages at the same cutoffs. Uses the published v1 score."""
    picked = [r for rows in by_cutoff.values() for r in rows if recommended(r)]
    every = [r for rows in by_cutoff.values() for r in rows]

    def rate(rows: list[dict]) -> float | None:
        return sum(r["abandoned"] for r in rows) / len(rows) if rows else None

    return {
        "recommended": len(picked),
        "recommended_abandoned": rate(picked),
        "all": len(every),
        "all_abandoned": rate(every),
    }


def alive(row: dict) -> bool:
    """A commit by a person or a release in the 90 days before the cutoff."""
    days = [d for d in (row["commit_days"], row["release_recency_days"]) if d is not None]
    return bool(days) and min(days) <= 90


OUTCOMES = {
    "Archived on GitHub": "abandoned_archived",
    "Marked Inactive on PyPI": "abandoned_inactive",
    "No release or commit for the year": "abandoned_silent",
}


def subset_means(
    by_cutoff: dict[date, list[dict]], keep: Callable[[dict], bool], tuned: dict[str, float]
) -> dict | None:
    """Every signal again on the packages that pass `keep`, at the same 5% warning budget.
    Cutoffs with no abandoned package left in the subset are skipped, since nothing can be measured."""
    parts = []
    for rows in by_cutoff.values():
        part = [r for r in rows if keep(r)]
        if sum(r["abandoned"] for r in part):
            parts.append(part)
    if not parts:
        return None
    out: dict = {
        "packages": statistics.mean(len(p) for p in parts),
        "abandoned": sum(r["abandoned"] for p in parts for r in p),
        "base_rate": statistics.mean(sum(r["abandoned"] for r in p) / len(p) for p in parts),
        "mean": {},
    }
    for name, f in signals(tuned).items():
        each = [measure(p, f) for p in parts]
        out["mean"][name] = {
            m: statistics.mean(e[m] for e in each) for m in ("precision", "recall", "pr_auc")
        }
    return out


def stress_tests(by_cutoff: dict[date, list[dict]], tuned: dict[str, float]) -> dict:
    """Tests the outcome definition cannot help with. "Abandoned" includes "no release and no commit
    for a year", which is close to what the score and the simple baselines read, so a signal could
    look good just by restating the label. Here the packages that were already quiet at the cutoff
    are removed, and the outcomes decided by a person (archived, marked Inactive) are scored apart."""
    out: dict = {
        "looked_alive": subset_means(by_cutoff, alive, tuned),
        "by_outcome": {},
    }
    for title, label in OUTCOMES.items():
        out["by_outcome"][title] = subset_means(
            by_cutoff, lambda r, label=label: r["label"] in ("healthy", label), tuned
        )
    return out


def scorecard_risk(row: dict) -> float:
    return NEVER if row["scorecard"] is None else -row["scorecard"]


def scorecard_comparison(by_cutoff: dict[date, list[dict]], tuned: dict[str, float]) -> dict | None:
    """Every signal again, on only the packages that have a Scorecard scan from before the cutoff.
    Scorecard cannot warn about a package it never scanned, so the full table would be unfair to it.
    """
    covered = {
        c: [r for r in rows if r.get("scorecard") is not None] for c, rows in by_cutoff.items()
    }
    if not all(covered.values()):
        return None
    every = {"OpenSSF Scorecard": scorecard_risk, **signals(tuned)}
    out: dict = {
        "coverage": statistics.mean(len(covered[c]) / len(by_cutoff[c]) for c in by_cutoff),
        "base_rate": statistics.mean(
            sum(r["abandoned"] for r in rows) / len(rows) for rows in covered.values()
        ),
        "mean": {},
    }
    for name, f in every.items():
        each = [measure(rows, f) for rows in covered.values()]
        out["mean"][name] = {
            m: statistics.mean(e[m] for e in each) for m in ("precision", "recall", "pr_auc")
        }
    return out


V1 = "Faultline (v1, as published)"
RESAMPLES = 2000


def interval(values: list[float]) -> tuple[float, float]:
    """The middle 95% of the values."""
    ordered = sorted(values)
    last = len(ordered) - 1
    return ordered[round(0.025 * last)], ordered[round(0.975 * last)]


def uncertainty(
    by_cutoff: dict[date, list[dict]],
    named: dict[str, Callable[[dict], float]],
    resamples: int = RESAMPLES,
    seed: int = 11,
) -> dict[str, dict]:
    """95% bootstrap intervals for every signal, and for v1 minus that signal.

    Whole repositories are resampled, with all their cutoffs together, because the same repository
    appears at several cutoffs. Every signal is measured on the same resample, so the differences
    are paired."""
    repos = sorted({r["repo"] for rows in by_cutoff.values() for r in rows})
    prepared = [
        (
            [r["repo"] for r in rows],
            [r["abandoned"] for r in rows],
            {n: [f(r) for r in rows] for n, f in named.items()},
        )
        for rows in by_cutoff.values()
    ]
    rng = random.Random(seed)
    draws: dict[str, dict[str, list[float]]] = {n: {"precision": [], "pr_auc": []} for n in named}
    for _ in range(resamples):
        times = dict.fromkeys(repos, 0)
        for repo in rng.choices(repos, k=len(repos)):
            times[repo] += 1
        sums = {n: [0.0, 0.0] for n in named}
        for owners, bad, risks in prepared:
            index = [i for i, repo in enumerate(owners) for _ in range(times[repo])]
            if not index:
                continue
            b = [bad[i] for i in index]
            k = max(1, round(BUDGET * len(index)))
            for n, values in risks.items():
                v = [values[i] for i in index]
                sums[n][0] += precision_at(v, b, k)[0] / len(prepared)
                sums[n][1] += average_precision(v, b) / len(prepared)
        for n, (precision, area) in sums.items():
            draws[n]["precision"].append(precision)
            draws[n]["pr_auc"].append(area)
    out = {}
    for n, d in draws.items():
        out[n] = {"precision": interval(d["precision"]), "pr_auc": interval(d["pr_auc"])}
        if n != V1:
            for m in ("precision", "pr_auc"):
                gap = [a - b for a, b in zip(draws[V1][m], d[m], strict=True)]
                out[n][f"v1_minus_{m}"] = interval(gap)
    return out


def verdict(low: float, high: float) -> str:
    if low > 0:
        return "Faultline is better"
    if high < 0:
        return "Faultline is worse"
    return "too close to call"


def report(
    by_cutoff: dict[date, list[dict]], tuned: dict[str, float], resamples: int = RESAMPLES
) -> dict:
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
    out["lead_time"] = {}
    for name in next(iter(out["cutoffs"].values()))["signals"]:
        each = [c["signals"][name] for c in out["cutoffs"].values()]
        out["mean"][name] = {
            m: statistics.mean(e[m] for e in each) for m in ("precision", "recall", "pr_auc")
        }
        out["lead_time"][name] = lead_time(by_cutoff, signals(tuned)[name])
    out["scorecard"] = scorecard_comparison(by_cutoff, tuned)
    out["recommendations"] = recommendation_check(by_cutoff)
    out["stress"] = stress_tests(by_cutoff, tuned)
    named = {n: f for n, f in signals(tuned).items() if n in out["mean"]}
    out["uncertainty"] = uncertainty(by_cutoff, named, resamples)
    out["base_rate"] = statistics.mean(
        c["abandoned"] / c["at_risk"] for c in out["cutoffs"].values()
    )
    return out


def stress_markdown(stress: dict) -> list[str]:
    def table(block: dict) -> list[str]:
        rows = [
            "| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |",
            "| --- | --- | --- | --- |",
        ]
        for name, m in block["mean"].items():
            rows.append(
                f"| {name} | {m['precision']:.1%} | {m['recall']:.1%} | {m['pr_auc']:.3f} |"
            )
        return rows

    lines = [
        "",
        "## Stress tests",
        "",
        'The outcome "abandoned" includes no release and no commit for a year, which is close to '
        + "what the score and the simple baselines read. These two views remove that advantage.",
    ]
    block = stress["looked_alive"]
    if block:
        lines += [
            "",
            "### Only packages that looked alive at the cutoff",
            "",
            "Packages with a commit by a person or a release in the 90 days before the cutoff. "
            + f"About {block['packages']:,.0f} packages per cutoff, {block['abandoned']} abandoned "
            + f"in all. A random warning list would be right {block['base_rate']:.1%} of the time.",
            "",
            *table(block),
        ]
    for title, block in stress["by_outcome"].items():
        if block:
            lines += [
                "",
                f"### Outcome: {title}",
                "",
                f"{block['abandoned']} abandoned packages across the four cutoffs, compared with the "
                + "packages that stayed healthy. A random warning list would be right "
                + f"{block['base_rate']:.1%} of the time.",
                "",
                *table(block),
            ]
    return lines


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
    lines += [
        "",
        "## How sure we are",
        "",
        "95% intervals from resampling whole repositories. Faultline (v1) is called better or worse "
        + "than a signal only if the interval for the difference in warnings that were right does "
        + "not include zero.",
        "",
        "| Signal | Warnings that were right | Faultline v1 minus this signal | Verdict |",
        "| --- | --- | --- | --- |",
    ]
    for name, u in result["uncertainty"].items():
        low, high = u["precision"]
        gap = u.get("v1_minus_precision")
        if gap:
            cells = f"{100 * gap[0]:+.1f} to {100 * gap[1]:+.1f} points | {verdict(*gap)}"
        else:
            cells = "|"
        lines.append(f"| {name} | {low:.1%} to {high:.1%} | {cells} |")
    lines += ["", "## Each cutoff, warnings that were right", ""]
    lines.append("| Signal | " + " | ".join(cutoffs) + " |")
    lines.append("| --- |" + " --- |" * len(cutoffs))
    for name in result["mean"]:
        cells = [f"{result['cutoffs'][c]['signals'][name]['precision']:.1%}" for c in cutoffs]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## How far ahead",
        "",
        "For each abandoned package that was on a warning list: the time from the first cutoff that "
        + "warned about it to the day it was abandoned (archived, marked Inactive, or 12 months "
        + "after its last release or commit).",
        "",
        "| Signal | Abandoned packages warned about | Median months ahead |",
        "| --- | --- | --- |",
    ]
    for name, t in result["lead_time"].items():
        ahead = "n/a" if t["median_months"] is None else f"{t['median_months']:.1f}"
        lines.append(f"| {name} | {t['packages']} | {ahead} |")
    card = result["scorecard"]
    if card:
        lines += [
            "",
            "## Against OpenSSF Scorecard",
            "",
            f"Scorecard published a scan from before the cutoff for {card['coverage']:.0%} of the "
            + "packages. Every signal is measured again on those packages only. A random warning "
            + f"list would be right {card['base_rate']:.1%} of the time here.",
            "",
            "| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |",
            "| --- | --- | --- | --- |",
        ]
        for name, m in card["mean"].items():
            lines.append(
                f"| {name} | {m['precision']:.1%} | {m['recall']:.1%} | {m['pr_auc']:.3f} |"
            )
    lines += stress_markdown(result["stress"])
    rec = result["recommendations"]
    if rec["recommended"]:
        lines += [
            "",
            "## Did recommended packages stay healthy?",
            "",
            "| | Package-dates | Abandoned within 12 months |",
            "| --- | --- | --- |",
            f"| Would have been recommended | {rec['recommended']:,} | {rec['recommended_abandoned']:.1%} |",
            f"| All packages | {rec['all']:,} | {rec['all_abandoned']:.1%} |",
        ]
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
    scans = scorecard.load()
    if not scans:
        print("no Scorecard scans yet (evaluation.scorecard); leaving it out", file=sys.stderr)
    if not stars:
        print("no star counts yet (evaluation.stars); leaving the stars row out", file=sys.stderr)

    print("tuning on the first five cutoffs", file=sys.stderr)
    tuned = tune([load(c, labels, stars, scans) for c in TUNE])
    (WORK / "tuned_weights.json").write_text(json.dumps(tuned, indent=2), encoding="utf-8")
    print("weights saved; opening the last four cutoffs", file=sys.stderr)

    result = report({c: load(c, labels, stars, scans) for c in REPORT}, tuned)
    (WORK / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    text = markdown(result, tuned)
    (WORK / "results.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
