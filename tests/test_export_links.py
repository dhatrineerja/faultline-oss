import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ops"))

import export_site_data as ex


def test_links_are_direct_tracked_and_use_display_names(tmp_path):
    con = duckdb.connect()
    con.execute(
        "create table health_score as select * from (values ('App'), ('typing_extensions')) t(package)"
    )
    con.execute(
        "create table int_dep_depth as select * from (values "
        "('app', 'typing-extensions', 1), ('app', 'external', 1), ('app', 'typing-extensions', 2)) "
        "t(package, dep, depth)"
    )
    ex.export_links(con, tmp_path)
    assert (tmp_path / "dependencies.csv").read_text().splitlines() == [
        "package,dependency",
        "App,typing_extensions",
    ]
