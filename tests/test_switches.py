from faultline.ingestion.switches import count, sql_for, unpack

TRACKED = {"old-lib": "old_lib", "new-lib": "new-lib", "common": "common"}


def _event(who, dropped, added, recent=False):
    return {"who": who, "dropped": dropped, "added": added, "recent": recent}


def _others(n):
    """Publishers that dropped something unrelated and added nothing."""
    return [_event(f"other{i}", ["something"], []) for i in range(n)]


def test_counts_publishers_once_and_keeps_the_tracked_spelling():
    events = [_event(f"p{i}", ["old-lib"], ["new-lib"], recent=i < 2) for i in range(6)]
    events += [_event("p0", ["old-lib"], ["new-lib"])] * 50  # one publisher, many packages
    assert count(events + _others(100), TRACKED) == [
        {
            "package": "old_lib",
            "switched_to": "new-lib",
            "publishers": 6,
            "recent": 2,
            "dropped_by": 6,
        }
    ]


def test_too_few_publishers_is_not_a_switch():
    events = [_event(f"p{i}", ["old-lib"], ["new-lib"]) for i in range(4)]
    assert count(events + _others(100), TRACKED) == []


def test_something_everyone_adds_is_not_a_switch():
    events = [_event(f"p{i}", ["old-lib"], ["common"]) for i in range(10)]
    events += [_event(f"q{i}", ["something"], ["common"]) for i in range(90)]
    assert count(events, TRACKED) == []


def test_unpack_reads_tuples_written_as_lists_or_objects():
    want = [_event("1", ["a"], ["b"], True)]
    assert unpack([{"events": [["1", ["a"], ["b"], 1]]}]) == want
    assert unpack([{"events": [{"1": "1", "2": ["a"], "3": ["b"], "4": 1}]}]) == want


def test_the_query_reads_one_part_and_ignores_extras():
    assert "% 16 = 3" in sql_for(3) and "extra" in sql_for(3)
