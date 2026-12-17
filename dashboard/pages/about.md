---
title: How the score works
hide_title: true
---

# How the score works

Formula version **v1**. The rules were written down before any data was looked at and are kept in the project repository: `docs/rules/definitions.md` and `config/score_v1.toml`.

## Measures

Each measure is turned into a 0 to 100 position among the tracked packages, then combined with fixed weights. The weights of the measures a package has are scaled to add up to 100.

| Measure | Weight | What it counts |
| --- | --- | --- |
| Maintainer activity | 20% | Distinct people who merged a pull request or published a release in 90 days |
| Contributor retention | 15% | Share of the earlier 90 days' contributors active again |
| Responsiveness | 15% | Median hours to a first maintainer reply on issues and pull requests |
| Pull request flow | 10% | Share of pull requests merged or closed within 30 days |
| Release recency | 10% | Days since the last PyPI release |
| Maintainer concentration | 10% | Fewest people behind half of the commits in about 6 months |
| Dependency risk | 15% | The weakest tracked package it depends on, counting less with each step down the tree. No dependencies means no risk |
| Open vulnerabilities | 5% | Counts only against a package: it applies when the newest release has an unfixed advisory in OSV, and is left out otherwise |

## Changes to the score

- **17 December 2026: open vulnerabilities added** as a penalty. Only the few packages with an unfixed advisory on their newest release moved, by 1 to 4 points.
- **17 December 2026: dependency risk added.** It was part of the formula from the start and was waiting for dependency data. Scores moved by about 11 points on average when it was switched on, without the projects themselves changing, so compare scores from before and after this date with care. The score without this measure is in the [data download](/data/) as `own_score`.

## Statuses

- **Scored**: enough data. Confidence is "normal" with four or more measures, "low" with two or three.
- **Dormant**: no merge or release by a person in the last 90 days. Scored from what exists; silence is the finding. A finished, stable package can look dormant.
- **Not matched**: no GitHub repository could be loaded.

## Limits

- Scores support decisions. They do not replace a security review, and they are not a prediction for any one package.
- Maintainer concentration describes a package, never a ranking of people. No individual is named.
- Small projects with few pull requests are scored on fewer measures and swing more.

## Data credits

Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the PyPI and GitHub Advisory sources). Package scores by Faultline (Dhatri Neerja), CC BY 4.0. The download counts that pick the tracked packages come from the hugovk top-pypi-packages list (ClickHouse PyPI download counts). Dependency data now feeds the score; advisory data from OSV marks packages with unfixed advisories.
