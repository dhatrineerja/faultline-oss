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

## Choices the owner has to make

1. **Dependencies that are not among the 2,000 tracked packages.** Many dependencies (for example small utility packages) are external. They have no own-health value, because they are not scored. Options:
   - **A (recommended):** leave them out of dependency risk and report how many dependency links this skips. Simple and honest; the risk is "worst among scored dependencies".
   - **B:** add the external dependencies that appear most often to the tracked set, so the important ones get a score. More coverage; more GitHub reads.
   - **C:** score external dependencies from PyPI facts only (release recency). Cheap, but mixes two kinds of score.
2. **Maintainers in the graph.** The plan lists maintainer concentration ("one person who maintains several critical packages"). Doing that needs account names in the graph. Recommended: keep person nodes out of any public store; compute counts per package in the private pipeline (for example "this package shares its few core maintainers with 3 other critical packages") and publish only the count. Never rank or name people.
3. **Where the graph lives.** The plan uses Neo4j AuraDB Free (50,000 nodes, 175,000 relationships, pauses after 3 idle days). If the measured graph is far below the cap, a plain DuckDB table with NetworkX covers every query the site needs, with nothing to keep awake. Decide after the sizes below.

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
