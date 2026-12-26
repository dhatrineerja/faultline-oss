from datetime import date
from xml.etree import ElementTree

import duckdb

from faultline import changes

DAY = date(2026, 12, 27)


def _facts(package="p", archived="false", inactive="false", advisories="0", release_days="10"):
    return {
        "package": package,
        "archived": archived,
        "inactive": inactive,
        "advisories": advisories,
        "release_days": release_days,
    }


def test_each_kind_of_change():
    base = _facts()
    assert changes.compare(base, _facts(archived="true")) == ["archived"]
    assert changes.compare(_facts(archived="true"), base) == ["unarchived"]
    assert changes.compare(base, _facts(inactive="true")) == ["inactive"]
    assert changes.compare(base, _facts(advisories="2")) == ["advisory"]
    assert changes.compare(_facts(advisories="1"), _facts(advisories="2")) == []
    assert changes.compare(_facts(advisories="1"), base) == ["advisory_fixed"]
    assert changes.compare(_facts(release_days="365"), _facts(release_days="0")) == [
        "released_again"
    ]
    assert changes.compare(_facts(release_days="364"), _facts(release_days="0")) == []
    assert changes.compare(_facts(release_days="400"), _facts(release_days="401")) == []


def test_an_unknown_value_is_not_a_change():
    blank = _facts(archived="", inactive="", advisories="", release_days="")
    full = _facts(archived="true", inactive="true", advisories="3", release_days="1")
    assert changes.compare(blank, full) == changes.compare(full, blank) == []


def test_a_new_package_brings_no_old_news():
    assert changes.find([], [_facts(archived="true")], DAY) == []


def _con(**columns):
    con = duckdb.connect()
    row = {"is_archived": "false", "open_advisories": "0", "release_recency_days": "5", **columns}
    picked = ", ".join(f"{v} as {k}" for k, v in row.items())
    con.execute(
        "create table health_score as "
        f"select 'a<b' as package, 'scored' as status, null::boolean as is_inactive, {picked}"
    )
    return con


def test_builds_report_a_change_once_and_keep_it(tmp_path):
    lake, out, static = tmp_path / "lake", tmp_path / "out", tmp_path / "static"
    run = lambda con: changes.update(con, lake, out, static, False, False)
    assert run(_con()) == 0
    assert run(_con(is_archived="true")) == 1
    assert run(_con(is_archived="true")) == 0
    rows = changes.read(out / "changes.csv")
    assert [(r["package"], r["kind"]) for r in rows] == [("a<b", "archived")]
    for path in (static / "feeds" / "a-b.xml", static / "all-changes.xml"):
        root = ElementTree.parse(path).getroot()
        titles = [e.text for e in root.findall("{*}entry/{*}title")]
        assert titles == ["a<b was archived on GitHub"]


def test_a_package_without_changes_has_a_valid_empty_feed(tmp_path):
    changes.write_feeds(["quiet"], [], tmp_path / "feeds", "2026-12-26")
    root = ElementTree.parse(tmp_path / "feeds" / "quiet.xml").getroot()
    assert root.findall("{*}entry") == []
    assert root.find("{*}updated").text == "2026-12-26T00:00:00Z"


def test_every_package_gets_a_feed_even_without_a_repository(tmp_path):
    # its page links to the feed, and one missing file stops the whole site build
    con = _con(is_archived="null::boolean")
    con.execute("update health_score set status = 'unmapped'")
    changes.update(con, tmp_path / "lake", tmp_path / "out", tmp_path / "static", False, False)
    assert (tmp_path / "static" / "feeds" / "a-b.xml").exists()
