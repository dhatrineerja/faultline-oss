from faultline.ingestion.osv import count_distinct


def test_no_advisories():
    assert count_distinct([], {}) == 0


def test_aliases_count_once():
    aliases = {"GHSA-a": {"CVE-1"}, "PYSEC-1": {"CVE-1"}, "GHSA-b": {"CVE-2"}}
    assert count_distinct(["GHSA-a", "PYSEC-1", "GHSA-b"], aliases) == 2


def test_alias_chain_merges_groups():
    aliases = {"GHSA-a": {"CVE-1"}, "PYSEC-2": {"CVE-2"}, "PYSEC-3": {"CVE-1", "CVE-2"}}
    assert count_distinct(["GHSA-a", "PYSEC-2", "PYSEC-3"], aliases) == 1
