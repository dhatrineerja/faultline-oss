"""The forecast record: lock every signal's ranking each quarter, grade it a year later.

The rules are in docs/rules/forecast-record.md. Locked files are never changed.

  python -m faultline.record lock      after `dbt run`; does nothing if this quarter has a list
  python -m faultline.record rehearse  the same as lock on any day, but writes nothing
  python -m faultline.record grade     grades every list that is at least 12 months old
"""

import argparse
import csv
import hashlib
import json
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation import pypi_history
from faultline.evaluation.compare import NEVER, faultline_risk, is_bot, measure, v1_weights
from faultline.evaluation.labels import fetch_activity, label
from faultline.evaluation.v2 import average, recency_rank
from faultline.lake.store import lake_dir

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "docs" / "record"
TUNED = ROOT / "config" / "record_tuned_weights.json"
FIRST = date(2027, 1, 1)
MAX_AGE_DAYS = 3
MIN_PACKAGES = 1000  # fewer means the data is broken, not that the world changed
SIGNALS = (
    "v1",
    "v2",
    "last_commit",
    "last_release",
    "stars",
    "tuned",
    "v1_no_dependency_risk",
    "blend",
)


def quarter(day: date) -> tuple[int, int]:
    return day.year, (day.month - 1) // 3


def bots() -> set[str]:
    with (ROOT / "transform" / "seeds" / "bots.csv").open(encoding="utf-8", newline="") as f:
        return {row["name"].lower() for row in csv.DictReader(f)}


def still_going(row: dict) -> bool:
    """Not abandoned yet on the day the list is made, so there is something left to test."""
    seen = [d for d in (row["commit_days"], row["release_recency_days"]) if d is not None]
    return not row["is_archived"] and not row["is_inactive"] and bool(seen) and min(seen) <= 365


def positions(values: list[float]) -> list[float]:
    """Each value's place from 0 (least worrying) to 1 (most), equal values sharing a place."""
    order = sorted(values)
    first = {}
    last = {}
    for i, v in enumerate(order):
        first.setdefault(v, i)
        last[v] = i
    top = max(len(order) - 1, 1)
    return [(first[v] + last[v]) / 2 / top for v in values]


def risks(rows: list[dict], tuned: dict[str, float]) -> list[dict]:
    """Every signal's risk value for every package, higher = more worrying."""
    v1 = v1_weights()

    def known(value: float | None) -> float:
        return NEVER if value is None else float(value)

    out = [
        {
            "package": r["package"],
            "repo": r["repo"],
            "v1": faultline_risk(v1)(r),
            "v2": NEVER if r["v2"] is None else -r["v2"],
            "last_commit": known(r["commit_days"]),
            "last_release": known(r["release_recency_days"]),
            "stars": NEVER if r["stars"] is None else -float(r["stars"]),
            "tuned": faultline_risk(tuned)(r),
            "v1_no_dependency_risk": faultline_risk({**v1, "dependency_risk": 0})(r),
        }
        for r in rows
    ]
    places = zip(
        positions([r["tuned"] for r in out]),
        positions([r["last_commit"] for r in out]),
        strict=True,
    )
    for r, (a, b) in zip(out, places, strict=True):
        r["blend"] = (a + b) / 2
    return out


def score_v2(rows: list[dict]) -> dict[str, float | None]:
    """Version 2 of the score (docs/rules/score-v2.md) for every tracked package."""
    commit = recency_rank({r["repo"]: r["commit_days"] for r in rows})
    release = recency_rank({r["package"]: r["release_recency_days"] for r in rows})
    return {
        r["package"]: average(
            {"commit": commit[r["repo"]], "release": release[r["package"]]}, ("commit", "release")
        )
        for r in rows
    }


def load_today(db: Path, lake: Path, today: date) -> tuple[list[dict], date]:
    """Every tracked package with its score parts, last commit by a person, and stars."""
    metas = sorted((lake / "repo_meta").glob("snapshot=*/part.parquet"))
    if not metas or (today - date.fromisoformat(metas[-1].parent.name[9:])).days > MAX_AGE_DAYS:
        raise SystemExit("repo_meta is out of date; run faultline.ingestion.repo_meta first")
    con = duckdb.connect(str(db), read_only=True)
    as_of = con.execute("select max(as_of) from health_score").fetchone()[0]
    as_of = date.fromisoformat(str(as_of)[:10])
    cursor = con.execute("select * from health_score where repo is not null order by package")
    columns = [d[0] for d in cursor.description]
    rows = [dict(zip(columns, r, strict=True)) for r in cursor.fetchall()]
    robots = bots()
    person: dict[str, date] = {}
    oldest: dict[str, date] = {}  # how far back the loaded commits of each repository go
    for repo, author, newest, first in con.execute(
        "select repo, coalesce(author_login, author_name, ''), max(committed_at), min(committed_at)"
        " from stg_gh_commits where committed_at < ? group by 1, 2",
        [today],
    ).fetchall():
        oldest[repo] = min(oldest.get(repo, first.date()), first.date())
        if not is_bot(author, robots):
            person[repo] = max(person.get(repo, newest.date()), newest.date())
    meta = {
        r[0]: r[1:]
        for r in con.execute(
            "select tracked_repo, found, last_commit_at, stargazers, is_archived "
            f"from read_parquet('{metas[-1].as_posix()}')"
        ).fetchall()
    }
    out = []
    for r in rows:
        found, last, stars, archived = meta.get(r["repo"], (False, None, None, None))
        if not found:
            continue
        day = person.get(r["repo"])
        if day is None and last:
            # No commit by a person in the loaded months, so it is older than all of them
            day = min(date.fromisoformat(last[:10]), oldest.get(r["repo"], today))
        out.append(
            {
                **r,
                "score": r["score_v1"],  # what the v1 signals start from, whichever is published
                "commit_days": (today - day).days if day else None,
                "stars": stars,
                "is_archived": bool(r["is_archived"] or archived),
            }
        )
    return out, as_of


def index() -> list[dict]:
    path = FOLDER / "index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save_index(entries: list[dict]) -> None:
    text = json.dumps(entries, indent=2) + "\n"
    (FOLDER / "index.json").write_text(text, encoding="utf-8", newline="\n")


def digest(path: Path) -> str:
    # line endings are normalised, because git may change them on Windows
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def write_list(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["package", "repo", *SIGNALS])
        for r in rows:
            # an empty cell: this signal cannot say anything about this package
            values = ["" if r[s] == NEVER else round(r[s], 4) for s in SIGNALS]
            writer.writerow([r["package"], r["repo"], *values])


def read_list(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return [
            {**r, **{s: float(r[s]) if r[s] else NEVER for s in SIGNALS}} for r in csv.DictReader(f)
        ]


def lock(db: Path, lake: Path, today: date, rehearse: bool = False) -> None:
    entries = [] if rehearse else index()
    if today < FIRST and not rehearse:
        print(f"the first list is due on {FIRST}")
        return
    if any(quarter(date.fromisoformat(e["locked_on"])) == quarter(today) for e in entries):
        print("this quarter already has a list")
        return
    rows, as_of = load_today(db, lake, today)
    if not 0 <= (today - as_of).days <= MAX_AGE_DAYS:
        raise SystemExit(f"scores are as of {as_of}, too far from {today}; nothing locked")
    v2 = score_v2(rows)  # ranked among all tracked packages, before the quiet ones are left out
    rows = [{**r, "v2": v2[r["package"]]} for r in rows if still_going(r)]
    if len(rows) < MIN_PACKAGES:
        raise SystemExit(f"only {len(rows)} packages; nothing locked")
    ranked = risks(rows, json.loads(TUNED.read_text(encoding="utf-8")))
    if rehearse:
        print(f"rehearsal for {today}: scores as of {as_of}, {len(ranked)} packages")
        for s in SIGNALS:
            silent = sum(r[s] == NEVER for r in ranked)
            print(f"  {s}: {silent} packages it cannot rank")
        return
    path = FOLDER / f"{today}.csv"
    if path.exists():
        raise SystemExit(f"{path.name} exists and is never overwritten")
    write_list(path, ranked)
    entries.append(
        {
            "locked_on": str(today),
            "scores_as_of": str(as_of),
            "packages": len(rows),
            "sha256": digest(path),
            "grade_after": str(today.replace(year=today.year + 1)),
        }
    )
    save_index(entries)
    print(f"locked {path.name}: {len(rows)} packages")


def quarters_around(start: date) -> list[date]:
    """The quarter edges from a year before `start` to a year after it."""
    months = [start.year * 12 + start.month - 1 + n for n in range(-12, 13, 3)]
    return [date(m // 12, m % 12 + 1, start.day) for m in months]


def outcomes(rows: list[dict], start: date) -> dict[str, str]:
    """The backtest's label for each package over the 12 months from `start`."""
    end = start.replace(year=start.year + 1)
    # the backtest's cache would answer with the releases known back then
    cache = Path(tempfile.mkdtemp())
    pypi_history.RELEASES, pypi_history.VERSIONS = cache / "releases.json", cache / "versions.json"
    history = pypi_history.load_releases(sorted({r["package"] for r in rows}))
    pairs = {
        (r["package"], v)
        for r in rows
        for day in (start, end)
        if (v := pypi_history.newest_before(history[r["package"]], str(day)))
    }
    meta = pypi_history.version_meta(pairs)
    robots = bots()
    headers = {"Authorization": f"Bearer {token('GITHUB_TOKEN')}"}
    with httpx.Client(timeout=90, headers=headers) as client:
        repos = sorted({r["repo"] for r in rows})
        edges = quarters_around(start)
        found = {repo: fetch_activity(client, repo, robots, edges) for repo in repos}
    unread = [repo for repo, a in found.items() if a is None]
    if unread:
        raise SystemExit(f"GitHub could not read {len(unread)} repositories; run again")
    out = {}
    for r in rows:
        name, a = r["package"], found[r["repo"]]
        releases = [
            (date.fromisoformat(at[:10]), bool((meta.get(f"{name}=={v}") or {}).get("inactive")))
            for v, at, _ in history[name]
        ]
        archived = date.fromisoformat(a["archived"]) if a["archived"] else None
        active = {date.fromisoformat(q) for q in a["active"]}
        out[name] = label(start, releases, a["found"], archived, active)
    return out


def score_card(rows: list[dict], labels: dict[str, str]) -> dict:
    """How each signal did on the packages whose outcome is known."""
    left_out = {"unknown", "already_abandoned"}
    known = [
        {**r, "abandoned": labels[r["package"]] != "healthy"}
        for r in rows
        if labels[r["package"]] not in left_out
    ]
    return {
        "checked": len(known),
        "left_out": len(rows) - len(known),
        "abandoned": sum(r["abandoned"] for r in known),
        "signals": {
            s: {k: round(v, 4) for k, v in measure(known, lambda r, s=s: r[s]).items()}
            for s in SIGNALS
        },
    }


def grade(today: date) -> None:
    entries = index()
    for e in entries:
        if "result" in e or date.fromisoformat(e["grade_after"]) >= today:
            continue
        path = FOLDER / f"{e['locked_on']}.csv"
        if digest(path) != e["sha256"]:
            raise SystemExit(f"{path.name} is not the file that was locked; not graded")
        rows = read_list(path)
        labels = outcomes(rows, date.fromisoformat(e["locked_on"]))
        with path.with_suffix(".outcomes.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["package", "outcome"])
            writer.writerows((r["package"], labels[r["package"]]) for r in rows)
        e["result"] = {"graded_on": str(today), **score_card(rows, labels)}
        save_index(entries)
        print(f"graded {path.name}: {e['result']['abandoned']} abandoned")
    print("grading done", file=sys.stderr)


def site_rows() -> list[dict]:
    """What the site shows: one line per list, or the date the first one is due."""
    lines = []
    for e in index():
        result = e.get("result") or {}
        done = result.get("signals") or {}
        checked = result.get("checked")
        lines.append(
            {
                "locked_on": e["locked_on"],
                "state": "graded" if result else "waiting",
                "packages": e["packages"],
                "grade_after": e["grade_after"],
                "v1_right": done.get("v1", {}).get("precision"),
                "last_commit_right": done.get("last_commit", {}).get("precision"),
                "random_right": round(result["abandoned"] / checked, 4) if checked else None,
            }
        )
    if not lines:
        due = {"locked_on": str(FIRST), "state": "due", "packages": 0}
        due["grade_after"] = str(FIRST.replace(year=FIRST.year + 1))
        lines.append({**due, "v1_right": None, "last_commit_right": None, "random_right": None})
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("step", choices=["lock", "rehearse", "grade"])
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "faultline.duckdb")
    args = parser.parse_args()
    load_dotenv()
    today = datetime.now(UTC).date()
    if args.step != "grade":
        # the database's views use paths relative to transform/
        import os

        lake = lake_dir().resolve()
        os.chdir(ROOT / "transform")
        lock(args.db.resolve(), lake, today, rehearse=args.step == "rehearse")
    else:
        grade(today)


if __name__ == "__main__":
    main()
