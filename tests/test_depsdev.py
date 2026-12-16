from faultline.ingestion.depsdev import candidate_versions, normalise, parse


def test_normalise_matches_pypi():
    assert normalise("Typing_Extensions") == "typing-extensions"
    assert normalise("zope.interface") == "zope-interface"


def test_candidate_versions_default_first_then_newest_live():
    doc = {
        "versions": [
            {"versionKey": {"version": "1"}, "publishedAt": "2020-01-01T00:00:00Z"},
            {"versionKey": {"version": "2"}, "publishedAt": "2021-01-01T00:00:00Z"},
            {
                "versionKey": {"version": "3"},
                "publishedAt": "2022-01-01T00:00:00Z",
                "isDefault": True,
            },
            {
                "versionKey": {"version": "4"},
                "publishedAt": "2023-01-01T00:00:00Z",
                "isDeprecated": True,
            },
        ]
    }
    assert candidate_versions(doc) == ["3", "2", "1"]
    assert candidate_versions(doc, limit=2) == ["3", "2"]
    assert candidate_versions({"versions": []}) == []


def test_parse_builds_nodes_and_edges():
    graph = {
        "nodes": [
            {"versionKey": {"name": "requests", "version": "2"}, "relation": "SELF"},
            {"versionKey": {"name": "Charset_Normalizer", "version": "3"}, "relation": "DIRECT"},
        ],
        "edges": [{"fromNode": 0, "toNode": 1, "requirement": ">=2"}],
    }
    row, nodes, edges = parse("requests", "2", graph)
    assert row["node_count"] == 2 and row["edge_count"] == 1 and row["found"]
    assert nodes[1]["dep"] == "charset-normalizer" and nodes[1]["relation"] == "DIRECT"
    assert edges == [
        {
            "package": "requests",
            "from_dep": "requests",
            "to_dep": "charset-normalizer",
            "requirement": ">=2",
        }
    ]
