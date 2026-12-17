from faultline.evaluation.pypi_history import merge, newest_before


def files(at, yanked=False):
    return [{"upload_time": at, "yanked": yanked}]


def test_pypi_fills_in_what_the_mirror_is_missing():
    doc = {"releases": {"3.1.3": files("2024-11-08T00:00:00")}}
    merged = merge(doc, [["2.3.4", "2023-05-08T00:00:00"]])
    assert [r[0] for r in merged] == ["2.3.4", "3.1.3"]


def test_mirror_keeps_packages_deleted_from_pypi():
    assert merge(None, [["1.0", "2020-01-01T00:00:00"]]) == [["1.0", "2020-01-01T00:00:00", False]]


def test_newest_before_ignores_later_and_yanked_releases():
    releases = [
        ["1.0", "2023-01-01T00:00:00", False],
        ["1.1", "2023-06-01T00:00:00", True],
        ["2.0", "2025-06-01T00:00:00", False],
    ]
    assert newest_before(releases, "2024-01-01") == "1.0"
    assert newest_before(releases, "2022-01-01") is None
