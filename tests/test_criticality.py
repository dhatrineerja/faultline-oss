from faultline.graph_compute.criticality import ranks


def test_used_by_important_packages_beats_used_by_obscure_ones():
    links = [("a", "core"), ("b", "core"), ("c", "core"), ("core", "deep"), ("x", "leaf")]
    r = ranks(links, {"core", "deep", "leaf"})
    assert r["deep"] < r["leaf"]  # one dependent each, but deep's dependent is important


def test_packages_nothing_depends_on_have_no_rank():
    assert "app" not in ranks([("app", "lib")], {"app", "lib"})


def test_ties_share_a_rank():
    assert ranks([("a", "x"), ("b", "y")], {"x", "y"}) == {"x": 1, "y": 1}


def test_empty_graph():
    assert ranks([], {"a"}) == {}
