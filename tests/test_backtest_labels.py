from datetime import date

from faultline.evaluation.labels import QUARTERS, has_human, label
from faultline.evaluation.lists import CUTOFFS, info_from
from faultline.sources.pypi_packages import github_repo

C = date(2024, 1, 1)
BEFORE = [(date(2023, 6, 1), False)]


def test_cutoffs_are_the_nine_locked_dates():
    assert len(CUTOFFS) == 9
    assert CUTOFFS[0] == date(2023, 10, 1) and CUTOFFS[-1] == date(2025, 10, 1)


def test_quarters_cover_a_year_before_the_first_cutoff_and_after_the_last():
    assert QUARTERS[0] == date(2022, 10, 1) and QUARTERS[-1] == date(2026, 10, 1)
    assert len(QUARTERS) == 17


def test_silent_for_the_whole_window():
    assert label(C, BEFORE, True, None, set()) == "abandoned_silent"


def test_one_commit_by_a_person_in_the_window_is_healthy():
    assert label(C, BEFORE, True, None, {date(2024, 10, 1)}) == "healthy"


def test_activity_after_the_window_does_not_count():
    assert label(C, BEFORE, True, None, {date(2025, 1, 1)}) == "abandoned_silent"


def test_archived_in_the_window_beats_activity():
    assert label(C, BEFORE, True, date(2024, 5, 3), {date(2024, 1, 1)}) == "abandoned_archived"


def test_archived_before_the_cutoff_is_not_a_prediction():
    assert label(C, BEFORE, True, date(2023, 12, 31), set()) == "already_abandoned"


def test_marked_inactive_by_the_end_of_the_window():
    releases = [*BEFORE, (date(2024, 3, 1), True)]
    assert label(C, releases, True, None, {date(2024, 1, 1)}) == "abandoned_inactive"


def test_already_silent_before_the_cutoff():
    assert label(C, [(date(2021, 1, 1), False)], True, None, set()) == "already_abandoned"


def test_missing_repository_with_no_later_release_is_unknown():
    assert label(C, BEFORE, False, None, set()) == "unknown"


def test_missing_repository_with_a_later_release_is_healthy():
    assert label(C, [*BEFORE, (date(2024, 6, 1), False)], False, None, set()) == "healthy"


def test_bot_commits_are_not_human():
    bot = {"author": {"name": "x", "user": {"login": "dependabot"}}}
    person = {"author": {"name": "A Person", "user": None}}
    assert not has_human({"nodes": [bot]}, {"dependabot"})
    assert has_human({"nodes": [bot, person]}, {"dependabot"})


def test_clickhouse_links_map_to_a_repo():
    info = info_from(["Docs, https://x.io", "Source, https://github.com/psf/requests"], "")
    assert github_repo(info) == "psf/requests"
