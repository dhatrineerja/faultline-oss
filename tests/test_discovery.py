import pytest

from faultline import discovery as d


@pytest.mark.parametrize(
    "licence",
    [
        "GPL-3.0-or-later",
        "GNU General Public License v2 (GPLv2)",
        "GNU Affero General Public License v3",
    ],
)
def test_strong_copyleft(licence):
    assert d.strong_copyleft(licence) and not d.permissive(licence)


@pytest.mark.parametrize(
    "licence",
    [
        "MIT",
        "",
        "LGPL-3.0-only",
        "GNU Library or Lesser General Public License (LGPL)",
        "GPLv2 with linking exception",
        "Apache-2.0 OR GPL-2.0-or-later",
        "Apache Software License; GNU General Public License v3 or later (GPLv3+)",
    ],
)
def test_not_flagged_when_there_is_another_way_to_use_it(licence):
    assert not d.strong_copyleft(licence)


def test_permissive():
    assert d.permissive("BSD-3-Clause") and d.permissive("MIT License")
    assert not d.permissive("Other/Proprietary License") and not d.permissive("")


def test_add_ons_are_not_alternatives():
    assert d.same_family("pytest", "pytest-mock") and d.same_family("requests-futures", "requests")
    assert not d.same_family("black", "ruff")


def test_similar_skips_itself_its_family_and_weak_matches():
    names = ["black", "black-extra", "ruff", "pillow"]
    vectors = [[1, 0], [1, 0.01], [0.9, 0.3], [0, 1]]
    found = d.similar(names, vectors)
    assert [b for a, b, _ in found if a == "black"] == ["ruff"]
    assert not [1 for a, _, _ in found if a == "pillow"]
