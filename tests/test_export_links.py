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


def test_weak_link_path_keeps_untracked_steps_and_marks_them(tmp_path):
    con = duckdb.connect()
    con.execute(
        "create table health_score as select * from (values ('App', 80.0), ('Old_Lib', 21.34)) "
        "t(package, own_score)"
    )
    con.execute(
        "create table int_weak_link as select * from (values "
        "('app', 1, 'middle'), ('app', 2, 'old-lib')) t(package, step, dep)"
    )
    ex.export_weak_links(con, tmp_path)
    assert (tmp_path / "weak_links.csv").read_text().splitlines() == [
        "package,step,name,tracked,own_score",
        "App,1,middle,false,",
        "App,2,Old_Lib,true,21.3",
    ]
