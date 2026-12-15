"""Publish the derived package-level tables as a separate Hugging Face dataset (CC BY 4.0).

Only package-level values leave the lake: the same columns the dashboard reads (see
export_site_data.PUBLIC_COLUMNS), with no usernames, events or per-person data. The raw lake
dataset stays private. The target dataset is created private if it does not exist; this script
never changes visibility. Nothing is uploaded when the scores are unchanged since the last upload.

Run from the repository root, after `dbt run` and `dbt test`:
  .venv/Scripts/python ops/publish_dataset.py [--repo owner/name] [--dry-run]
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "ops"))

from export_site_data import PUBLIC_COLUMNS

from faultline.env import load_dotenv, token

# Columns that would identify a person; the export must never contain them.
FORBIDDEN = {"login", "actor", "author", "email", "user", "username", "owner"}


def identifies_people(column: str) -> bool:
    """True if any whole word of the column name could point at a person."""
    return bool(set(column.lower().split("_")) & FORBIDDEN)


def build(db: Path, out: Path) -> dict:
    """Write scores.parquet, scores.csv, meta.json and README.md into `out`."""
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db), read_only=True)
    query = f"select {PUBLIC_COLUMNS} from health_score order by package"
    columns = [d[0] for d in con.execute(query + " limit 0").description]
    bad = [c for c in columns if identifies_people(c)]
    if bad:
        raise SystemExit(f"refusing to publish columns that may identify people: {bad}")
    con.execute(f"copy ({query}) to '{(out / 'scores.parquet').as_posix()}' (format parquet)")
    con.execute(f"copy ({query}) to '{(out / 'scores.csv').as_posix()}' (header, delimiter ',')")
    as_of, version = con.execute("select max(as_of), max(formula_version) from health_score").fetchone()
    counts = dict(con.execute("select status, count(*) from health_score group by 1").fetchall())
    meta = {
        "built_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "as_of": str(as_of),
        "formula_version": version,
        "packages": sum(counts.values()),
        "scored": counts.get("scored", 0),
        "dormant": counts.get("dormant", 0),
        "insufficient_data": counts.get("insufficient_data", 0),
        "unmapped": counts.get("unmapped", 0),
        "licence": "CC BY 4.0",
        "attribution": "Package scores by Faultline (Dhatri Neerja), CC BY 4.0.",
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    card = (ROOT / "ops" / "dataset_card.md").read_text(encoding="utf-8").format(**meta)
    (out / "README.md").write_text(card, encoding="utf-8")
    return meta


def default_repo() -> str:
    """<owner of the private lake dataset>/faultline-scores."""
    return token("HF_DATASET_REPO").split("/")[0] + "/faultline-scores"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(ROOT / "data" / "faultline.duckdb"))
    parser.add_argument("--repo", help="target dataset (default: HF_PUBLIC_DATASET_REPO, else <lake owner>/faultline-scores)")
    parser.add_argument("--dry-run", action="store_true", help="build the files, upload nothing")
    parser.add_argument("--out", default=str(ROOT / "data" / "public_dataset"))
    args = parser.parse_args()
    load_dotenv()
    out = Path(args.out)
    meta = build(Path(args.db), out)
    print(json.dumps(meta, indent=2))
    if args.dry_run:
        print("dry run: files built in", out)
        return

    from huggingface_hub import HfApi, hf_hub_download
    from huggingface_hub.errors import EntryNotFoundError, RepositoryNotFoundError

    repo = args.repo or os.environ.get("HF_PUBLIC_DATASET_REPO", "").strip() or default_repo()
    api = HfApi(token=token("HF_TOKEN"))
    api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)  # never changes visibility
    try:
        old = hf_hub_download(repo, "scores.csv", repo_type="dataset", token=token("HF_TOKEN"), force_download=True)
        if digest(Path(old)) == digest(out / "scores.csv"):
            print("scores unchanged since the last upload: nothing to do")
            return
    except (EntryNotFoundError, RepositoryNotFoundError):
        pass
    api.upload_folder(
        repo_id=repo,
        repo_type="dataset",
        folder_path=str(out),
        commit_message=f"Scores as of {meta['as_of']} (built {meta['built_at']})",
    )
    print(f"uploaded to {repo}")


if __name__ == "__main__":
    main()
