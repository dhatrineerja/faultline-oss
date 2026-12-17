from faultline.ingestion.downloads import rows_for, sql_for


def test_rows_keep_the_tracked_spelling_and_skip_unknown_names():
    answer = [{"project": "typing-extensions", "recent": "900", "previous": "300"}]
    assert rows_for(["typing_extensions", "not-there"], answer) == [
        {"package": "typing_extensions", "last_90_days": 900, "previous_90_days": 300}
    ]


def test_only_plain_names_go_into_the_query():
    sql = sql_for(["requests", "x'; drop table y; --"])
    assert "'requests'" in sql and "drop" not in sql
