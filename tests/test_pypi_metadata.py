from faultline.ingestion.pypi_metadata import about, parse


def _file(at, yanked=False):
    return {"upload_time_iso_8601": at, "yanked": yanked}


def test_parse_finds_last_release_and_flags_inactive():
    doc = {
        "info": {"version": "2.0", "classifiers": ["Development Status :: 7 - Inactive"]},
        "releases": {
            "1.0": [_file("2020-01-01T00:00:00Z")],
            "2.0": [_file("2021-06-01T00:00:00Z"), _file("2021-06-02T00:00:00Z")],
            "3.0": [_file("2022-01-01T00:00:00Z", yanked=True)],
            "4.0": [],
        },
    }
    row, releases = parse("demo", doc)
    assert row["inactive"] is True
    assert row["release_count"] == 3  # the empty version was never published
    assert row["last_release_at"] == "2021-06-01T00:00:00Z"  # a yanked release does not count
    assert {r["version"] for r in releases} == {"1.0", "2.0", "3.0"}


def test_a_project_pypi_lists_as_archived_is_inactive_and_an_unread_status_is_not():
    doc = {"info": {"version": "1.0", "classifiers": []}, "releases": {}}
    assert parse("demo", doc, "archived")[0]["inactive"] is True
    assert parse("demo", doc, "quarantined")[0]["inactive"] is True
    assert parse("demo", doc, "active")[0]["inactive"] is False
    assert parse("demo", doc, "")[0]["inactive"] is False


def test_licence_prefers_the_expression_then_classifiers_then_short_text():
    mit = "License :: OSI Approved :: MIT License"
    assert (
        about("a", {"license_expression": "Apache-2.0", "classifiers": [mit]})["license"]
        == "Apache-2.0"
    )
    assert about("a", {"classifiers": [mit], "license": "whatever"})["license"] == "MIT License"
    assert about("a", {"license": "BSD"})["license"] == "BSD"
    assert about("a", {"license": "Copyright\nPermission is hereby granted"})["license"] == ""
    assert about("a", {"keywords": "http, client", "summary": "  An  HTTP client "}) == {
        "package": "a",
        "summary": "An HTTP client",
        "keywords": "http client",
        "license": "",
    }
