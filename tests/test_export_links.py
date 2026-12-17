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


def test_discovery_export_flags_a_gpl_dependency_of_a_permissive_package(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    folder = tmp_path / "pypi" / "about" / "snapshot=2026-12-17"
    folder.mkdir(parents=True)
    table = pa.table(
        {
            "package": ["app", "gpl-lib", "untracked"],
            "summary": ["An app", "A library", "x"],
            "keywords": ["", "", ""],
            "license": ["MIT", "GPL-3.0-only", "MIT"],
        }
    )
    pq.write_table(table, folder / "part.parquet")
    con = duckdb.connect()
    con.execute(
        "create table health_score as select * from (values ('App'), ('gpl_lib')) t(package)"
    )
    con.execute(
        "create table int_dep_depth as select * from (values ('app', 'gpl-lib', 2)) t(package, dep, depth)"
    )
    ex.export_discovery(con, tmp_path, tmp_path, lambda texts: [[1, 0], [0, 1]])
    assert (tmp_path / "licence_flags.csv").read_text().splitlines()[1:] == [
        "App,gpl_lib,GPL-3.0-only,2"
    ]
    assert len((tmp_path / "catalog.csv").read_text().splitlines()) == 3
