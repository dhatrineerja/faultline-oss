"""How critical each package is to the rest of the graph, using PageRank.

Every "A depends on B" link passes some of A's importance to B, so a package ranks high when many
packages depend on it, and higher still when those packages are themselves widely depended on.
This is shown beside the health score and is not part of it.
"""

from collections.abc import Iterable

import networkx as nx


def ranks(links: Iterable[tuple[str, str]], tracked: set[str]) -> dict[str, int]:
    """Rank the tracked packages that something depends on, 1 = most critical.

    links are (package, direct dependency) pairs. Packages nothing depends on get no rank: they
    would all tie. Equal scores share a rank.
    """
    graph = nx.DiGraph()
    graph.add_edges_from(links)
    if not graph:
        return {}
    scores = nx.pagerank(graph, alpha=0.85)
    used = sorted(
        (p for p in tracked if p in graph and graph.in_degree(p) > 0),
        key=lambda p: (-scores[p], p),
    )
    out: dict[str, int] = {}
    previous, rank = None, 0
    for position, package in enumerate(used, start=1):
        value = round(scores[package], 12)
        if value != previous:
            previous, rank = value, position
        out[package] = rank
    return out
