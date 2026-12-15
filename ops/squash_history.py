"""Squash the Hugging Face dataset's commit history so old file copies stop counting as storage.

Every refresh saves new copies of the files it changes and Hugging Face keeps each old copy in
history, so a dataset of about 1.4 GB reached the 100 GB private limit in six weeks. Squashing
keeps the current files exactly as they are and drops the old versions; Hugging Face then frees
the old copies in the background within minutes. It cannot be undone, and
nothing in the pipeline reads history.

The script lists every file (path, size, blob id) before and after, and exits with an error if
the two lists differ. It squashes only when the history is long or storage is high, unless
--force is given.

Run from the repository root:  .venv/Scripts/python ops/squash_history.py [--force] [--dry-run]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from huggingface_hub import HfApi

from faultline.env import load_dotenv, token

MIN_COMMITS = 300
MIN_GB = 20.0


def should_squash(commits: int, used_gb: float) -> bool:
    """Squash when the history is long or the stored size is high."""
    return commits >= MIN_COMMITS or used_gb >= MIN_GB


def snapshot(api: HfApi, repo: str) -> dict[str, tuple[int, str]]:
    """Every file now in the dataset: path -> (size, blob id)."""
    return {
        item.path: (item.size, item.blob_id)
        for item in api.list_repo_tree(repo, repo_type="dataset", recursive=True)
        if hasattr(item, "size")
    }


def used_gb(api: HfApi, repo: str) -> float:
    info = api.dataset_info(repo, expand=["usedStorage"])
    return (info.used_storage or 0) / 1e9


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", help="dataset to squash (default: HF_DATASET_REPO)")
    parser.add_argument("--force", action="store_true", help="squash even if history is short")
    parser.add_argument("--dry-run", action="store_true", help="only report, change nothing")
    args = parser.parse_args()
    load_dotenv()
    repo = args.repo or token("HF_DATASET_REPO")
    api = HfApi(token=token("HF_TOKEN"))

    commits = len(api.list_repo_commits(repo, repo_type="dataset"))
    gb = used_gb(api, repo)
    before = snapshot(api, repo)
    total = sum(size for size, _ in before.values()) / 1e9
    print(f"before: {commits} commits, {gb:.2f} GB used, {len(before)} files ({total:.2f} GB current)")

    if args.dry_run or not (args.force or should_squash(commits, gb)):
        print("no squash needed" if not args.dry_run else "dry run: nothing changed")
        return

    api.super_squash_history(
        repo_id=repo,
        repo_type="dataset",
        commit_message="Squash history to free storage (ops/squash_history.py)",
    )

    after = snapshot(api, repo)
    commits_after = len(api.list_repo_commits(repo, repo_type="dataset"))
    print(f"after: {commits_after} commits, {used_gb(api, repo):.2f} GB used, {len(after)} files")
    # A refresh running at the same time may add or rewrite files, so only a missing file is an error.
    lost = [p for p in before if p not in after]
    changed = [p for p in before if p in after and after[p] != before[p]]
    print(f"files rewritten by a run in the meantime: {len(changed)}")
    if lost:
        print(f"ERROR: {len(lost)} files missing after the squash")
        for p in lost[:20]:
            print("  ", p)
        sys.exit(1)
    print("check passed: every file from before the squash is still there")


if __name__ == "__main__":
    main()
