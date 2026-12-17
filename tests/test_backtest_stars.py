from faultline.evaluation.stars import count_before


def pages_of(times):
    return lambda n: times[(n - 1) * 100 : n * 100]


TIMES = [f"2024-01-01T{i:05d}" for i in range(250)] + [f"2025-06-01T{i:05d}" for i in range(130)]


def test_counts_stars_before_a_date_across_pages():
    assert count_before("2025-01-01", 4, pages_of(TIMES)) == 250


def test_no_stars_yet():
    assert count_before("2023-01-01", 4, pages_of(TIMES)) == 0


def test_all_stars_before_the_date():
    assert count_before("2026-01-01", 4, pages_of(TIMES)) == 380


def test_a_repository_with_no_stars():
    assert count_before("2025-01-01", 0, pages_of([])) == 0


def test_beyond_what_github_will_page_through():
    def page(n):
        return ["2020-01-01T00:00:00"] * 100

    assert count_before("2025-01-01", 900, page) is None
