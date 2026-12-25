"""Backtest step 4b: compute the Faultline score as it would have been on each cutoff.

For each cutoff: build the lake as of that date (evaluation/snapshot.py), run the same dbt models
that produce the live score on it, and save the scores to data/backtest/scores/<cutoff>.csv.

Needs the history from evaluation/history.py (--sync downloads it from the private dataset) and the
labels step's cache of archive dates. PyPI facts come from ClickHouse's public dataset and
advisories from OSV; both are cached per cutoff.

  python -m faultline.evaluation.scores --sync            all nine cutoffs
  python -m faultline.evaluation.scores --cutoff 2024-01-01
"""

import argparse
import csv
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import duckdb
import httpx

from faultline.env import load_dotenv, token
from faultline.evaluation import pypi_history
from faultline.evaluation.labels import ACTIVITY
from faultline.evaluation.lists import CACHE, CUTOFFS, OUT
from faultline.evaluation.snapshot import HISTORY_START, Package, build
from faultline.ingestion.depsdev import normalise
from faultline.ingestion.osv import API as OSV_API
from faultline.ingestion.osv import SOURCES, count_distinct
from faultline.lake.store import lake_dir

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "data" / "backtest"


def pypi_as_of(cutoff: date, names: list[str]) -> dict[str, dict]:
    history = pypi_history.load_releases(names)
    newest = {n: pypi_history.newest_before(history[n], str(cutoff)) for n in names}
    meta = pypi_history.version_meta({(n, v) for n, v in newest.items() if v})
    out = {}
    for n in names:
        info = meta.get(f"{n}=={newest[n]}") or {} if newest[n] else {}
        out[n] = {
            "newest": newest[n],
            "releases": [(v, at) for v, at, yanked in history[n] if not yanked],
            "inactive": bool(info.get("inactive")),
            "requires": info.get("requires") or [],
        }
    return out


def advisories_as_of(client: httpx.Client, cutoff: date, newest: dict[str, str]) -> dict[str, int]:
    """Advisories published before the cutoff that affect each package's newest release then."""
    path = CACHE / "osv.json"
    cache: dict[str, list] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def ask(key: str) -> tuple[str, list]:
        name, version = key.split("==", 1)
        out, page = [], None
        while True:
            body = {"package": {"ecosystem": "PyPI", "name": name}, "version": version}
            if page:
                body["page_token"] = page
            resp = client.post(f"{OSV_API}/query", json=body)
            resp.raise_for_status()
            doc = resp.json()
            out += [
                [v["id"], (v.get("published") or "")[:10], v.get("aliases") or []]
                for v in doc.get("vulns") or []
                if v["id"].startswith(SOURCES) and not v.get("withdrawn")
            ]
            page = doc.get("next_page_token")
            if not page:
                return key, out

    keys = {n: f"{n}=={v}" for n, v in newest.items()}
    todo = sorted(set(keys.values()) - set(cache))
    if todo:
        with ThreadPoolExecutor(6) as pool:
            for key, found in pool.map(ask, todo):
                cache[key] = found
        path.write_text(json.dumps(cache), encoding="utf-8")
    counts = {}
    for name, key in keys.items():
        known = [v for v in cache[key] if v[1] and v[1] < str(cutoff)]
        counts[name] = count_distinct([v[0] for v in known], {v[0]: set(v[2]) for v in known})
    return counts


def archive_dates() -> dict[str, date | None]:
    out = {}
    for line in ACTIVITY.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        out[row["repo"]] = date.fromisoformat(row["archived"]) if row["archived"] else None
    return out


def run_dbt(folder: Path, cutoff: date) -> Path:
    db = folder / "scores.duckdb"
    as_of = cutoff - timedelta(days=1)
    variables = {
        "lake_dir": (folder / "lake").as_posix(),
        "config_dir": (folder / "config").as_posix(),
        "as_of": str(as_of),
        "score_formula_version": "v1",
        "backfill_days": (as_of - HISTORY_START).days,
    }
    env = {**os.environ, "DBT_DUCKDB_PATH": db.as_posix(), "DBT_LAKE_DIR": variables["lake_dir"]}
    dbt = str(Path(sys.executable).parent / "dbt")
    for command in (["seed"], ["run", "--exclude", "int_shared_maintainers"]):
        subprocess.run(
            [dbt, *command, "--profiles-dir", ".", "--vars", json.dumps(variables)],
            cwd=ROOT / "transform",
            env=env,
            check=True,
        )
    return db


def listed(path: Path, cutoff: date, only: set[str] | None = None) -> list[tuple[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return [
            (r["package"], r["github_repo"])
            for r in csv.DictReader(f)
            if r["cutoff"] == str(cutoff) and (only is None or r["github_repo"] in only)
        ]


def score_cutoff(
    cutoff: date,
    history: Path,
    packages: list[tuple[str, str]],
    snapshots: Path = WORK / "snapshots",
    results: Path = WORK / "scores",
) -> Path:
    names = sorted(normalise(p) for p, _ in packages)
    with httpx.Client(timeout=180) as client:
        raw = pypi_as_of(cutoff, names)
        newest = {n: raw[n]["newest"] for n in names if raw[n]["newest"]}
        advisories = advisories_as_of(client, cutoff, newest)
    pypi = {
        n: Package(
            releases=raw[n]["releases"],
            inactive=raw[n]["inactive"],
            requires=raw[n]["requires"],
            advisories=advisories.get(n, 0),
        )
        for n in names
    }
    folder = snapshots / str(cutoff)
    build(folder, cutoff, packages, history, archive_dates(), pypi)
    db = run_dbt(folder, cutoff)
    out = results / f"{cutoff}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(db.as_posix(), read_only=True) as con:
        con.execute(
            f"copy (select * from health_score order by package) to '{out.as_posix()}' (header)"
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--cutoff", type=date.fromisoformat, help="only this cutoff")
    parser.add_argument("--sync", action="store_true", help="download the history first")
    parser.add_argument("--history", type=Path, help="history folder (default: the lake)")
    parser.add_argument("--only", nargs="+", help="only these repositories (for a trial run)")
    args = parser.parse_args()
    load_dotenv()
    if args.sync:
        from huggingface_hub import snapshot_download

        snapshot_download(
            repo_id=token("HF_DATASET_REPO"),
            repo_type="dataset",
            token=token("HF_TOKEN"),
            local_dir=lake_dir(),
            allow_patterns=["backtest/history/**"],
        )
    history = (args.history or lake_dir() / "backtest" / "history").resolve()
    for cutoff in [args.cutoff] if args.cutoff else CUTOFFS:
        packages = listed(OUT, cutoff, set(args.only) if args.only else None)
        out = score_cutoff(cutoff, history, packages)
        print(f"{cutoff}: scores written to {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
