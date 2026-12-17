# Graph model (Stage 4)

Status: draft of 16 December 2026, written before any graph score exists. The formula for dependency risk is already fixed in [definitions.md](definitions.md); this page says how the graph is built, what is measured, and which choices the owner still has to make. Nothing here changes a weight or a threshold.

## Source

deps.dev returns, for one release of a package, its resolved dependency tree: the release itself (`SELF`), its direct dependencies (`DIRECT`) and everything below them (`INDIRECT`), with the links between them. `ops` loads this for every tracked package with `python -m faultline.ingestion.depsdev` (about 4,000 paced requests, no quota stated by deps.dev) and stores three tables under `depsdev/` in the lake, one snapshot per day:

| Table | One row is | Columns |
| --- | --- | --- |
| packages | a tracked package | package, found, version used, node and edge counts, error |
| nodes | a package that appears in a tree | package (the tree owner), dep, dep version, relation |
| edges | a "needs" link in a tree | package, from, to, requirement |

If deps.dev has not analysed the newest release yet, the loader tries the next two newest releases. Names are PyPI-normalised (lower case, runs of `-`, `_`, `.` become `-`).

## Graph in the database

- **Node:** a package name (tracked or external).
- **Edge `NEEDS`:** package A needs package B, taken from the union of all trees. The version of B is not part of the node, so an edge says "the newest release of A needs some release of B".
- **Depth of a dependency** from package p: the length of the shortest path from p to it. A direct dependency has depth 1, so its discount in the formula is 0.6^0 = 1.
- **Cycles** are rare in dependency data; the shortest-path depth is unaffected by them.

## Definitions (these follow the committed formula)

- **Dependency risk of p** = the largest value of (100 − OwnHealth(d)) × 0.6^(depth(d) − 1) over the dependencies d of p that have an own-health value. OwnHealth is the score without its dependency term, which avoids a circular score.
- **Blast radius of d** = the packages that need d at any depth. Reported as a count and a list. It describes a package, not people.
- **Criticality** = PageRank over the NEEDS edges, computed offline with NetworkX and written back as a column of the marts.

## Decisions (owner approved, 16 December 2026)

1. **Dependencies outside the tracked set:** left out of dependency risk. The share skipped (about 6% of links) is reported, not hidden.
2. **Maintainers in the graph:** counts per package only, computed in the private pipeline. No person nodes in any public store. People are never named or ranked. The shared-maintainer count (`int_shared_maintainers`) stays private for now: not on the site, not in the public dataset, not in the score. Decide on showing it after the backtest (owner, 17 December 2026).
3. **Where the graph lives:** a DuckDB table plus NetworkX (computed offline). No Neo4j: the graph is about 4% of the free cap and nothing needs to be kept awake.
4. **Packages with no dependencies (747):** dependency risk is zero by definition, so they get full health on that term.

## Size check (first full load, 16 December 2026)

| Measure | Value |
| --- | --- |
| Tracked packages loaded | 1,963 of 2,000 |
| Packages with no answer from deps.dev | 37 (deps.dev has no dependency data for their three newest releases) |
| Distinct packages in the graph | 2,127 (4% of the 50,000-node free cap) |
| NEEDS edges (distinct) | 5,460 (3% of the 175,000-relationship cap) |
| Dependency links that point to a tracked package | 14,644 of 15,582 (94%) |
| Direct dependency links that point to a tracked package | 4,595 of 4,864 (94%) |
| Largest tree | 159 packages |
| Packages with no dependencies at all | 747 (38%) |

What the numbers say about the open choices:

- **Choice 1 (external dependencies):** only about 6% of links point outside the tracked set, so option A (leave them out and report the share) loses little. Options B and C are not worth their cost now.
- **Choice 3 (where the graph lives):** 2,127 nodes and 5,460 edges are tiny. A DuckDB table with NetworkX answers every query the site needs, with nothing to keep awake. Neo4j is only worth adding if we want Cypher path queries for a demo.
- **A fourth choice, new:** 747 packages have no dependencies. Their dependency risk is not "unknown". It is zero risk by definition. Recommended: score them as full health on that term (risk 0), and set `graph_terms_included` true for them. The alternative, leaving the term out for them, would rescale weights differently for 38% of packages and make scores harder to compare.
