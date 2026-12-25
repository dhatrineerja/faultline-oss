---
license: cc-by-4.0
pretty_name: Faultline package health scores
language:
  - en
tags:
  - software-supply-chain
  - open-source
  - pypi
  - package-health
size_categories:
  - 1K<n<10K
---

# Faultline package health scores

Health scores for about 2,000 widely used PyPI packages that have a GitHub repository, from the open-source project **Faultline** (code: <https://github.com/dhatrineerja/faultline-oss>). A score shows recent maintenance activity. It supports a decision and does not replace a security review.

- **Scores as of:** {as_of} (the 90 days up to the end of that day)
- **Dataset built:** {built_at}
- **Formula version:** {formula_version} (rules and tests in `docs/rules/score-v2.md` of the repository)
- **Packages:** {packages} ({scored} scored, {dormant} dormant, {unmapped} not matched to a GitHub repository)

## Files

| File | Content |
| --- | --- |
| `scores.parquet`, `scores.csv` | One row per package (the same data in two formats) |
| `meta.json` | Build time, as-of day, formula version and counts |

## Columns of `scores`

| Column | Meaning |
| --- | --- |
| `package`, `repo` | PyPI name and GitHub repository |
| `as_of` | Last day covered by the measures |
| `formula_version` | Version of the scoring rules |
| `status` | `scored`, `dormant` (no merge or release by a person in the last 90 days), `insufficient_data`, or `unmapped` |
| `score` | 0 to 100, higher is healthier: the average of `pct_last_commit` and `pct_release_recency`. Empty when neither is known |
| `confidence` | `normal` (both dates known) or `low` (one of them) |
| `last_commit_days`, `pct_last_commit` | Days since the last commit by a person, and its position among the tracked repositories |
| `score_v1` | Version 1 of the score, kept for comparison |
| `n_components`, `graph_terms_included` | Version 1 only: number of measures it could compute, and whether its dependency term was included |
| `is_archived`, `is_inactive` | Repository archived on GitHub; marked Inactive on PyPI |
| `maintainer_activity` | People who merged a pull request or released in 90 days |
| `contributor_retention` | Share of the earlier 90 days' contributors active again |
| `responsiveness_hours` | Median hours to a first maintainer reply |
| `pr_flow` | Share of pull requests merged or closed within 30 days |
| `release_recency_days` | Days since the last PyPI release |
| `bus_factor` | Fewest people behind half of the commits in about six months (a property of the package, never a ranking of people) |
| `dependencies_total` | Packages in its dependency tree (direct and indirect), from deps.dev |
| `dependency_risk` | 0 to 100, higher is riskier: the worst own score among tracked dependencies, discounted by 0.6 per extra step; 0 when there are none. Part of `score_v1` only |
| `dependents_total`, `dependents_direct` | Tracked packages that have it in their tree, and that depend on it directly |
| `possibly_stable` | True for a package that is quiet (dormant, or a score under 50 with no release in 120 days) but used by 10 or more tracked packages, not archived or inactive, and with no unfixed advisory. A label for reading the score; it is not part of it |
| `open_advisories` | Unfixed security advisories (OSV: PyPI and GitHub Advisory sources) affecting the newest release. Not part of the score |
| `pct_*` | Each measure's 0 to 100 position among the tracked packages (100 is best) |

No usernames, events or per-person data are included.

## Reading the scores

A low score means **low recent activity** or that the package may **need support**. It is not a verdict on any person or project. A finished, stable package can look dormant. Scores with `confidence = low` rest on one date instead of two. Scores of different formula versions cannot be compared.

## Licence and attribution

Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit as: **Package scores by Faultline (Dhatri Neerja), CC BY 4.0.**

Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the PyPI and GitHub Advisory sources).
