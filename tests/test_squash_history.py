import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ops"))

import squash_history as sq


def test_short_small_history_is_left_alone():
    assert not sq.should_squash(commits=50, used_gb=2.0)


def test_long_history_is_squashed():
    assert sq.should_squash(commits=sq.MIN_COMMITS, used_gb=1.0)


def test_high_storage_is_squashed_even_if_history_is_short():
    assert sq.should_squash(commits=10, used_gb=sq.MIN_GB)
