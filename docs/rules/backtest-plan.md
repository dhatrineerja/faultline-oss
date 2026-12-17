# Backtest plan (Stage 6 preparation)

The question: if we had computed the Faultline score on a past date, would the lowest-scoring packages have been the ones that were abandoned in the following 12 months, and does it beat simpler signals?

The rules (outcome label, nine cutoffs, tuning split, baselines, 5% warning line) are locked in [definitions.md](definitions.md). This file is about how to run it. All figures were measured on 17 December 2026.

## What is feasible

| Need | Source | Status |
| --- | --- | --- |
| Top 2,000 packages as of each cutoff | ClickHouse public PyPI dataset (`pypi.pypi_downloads_per_day`, daily since 2016) | Free, no account, about 2 seconds per cutoff. BigQuery is not needed |
| Commits, pull requests, issues, releases back to October 2022 | GitHub GraphQL | About 3.3 million items for today's 1,647 repos (estimated from a random sample of 200): about 47,000 points, or 12 hours at 4,000 points an hour |
| Archived date (outcome) | GitHub `archivedAt` | Available |
| Release dates and the Inactive classifier at a past date | PyPI release history, per-release classifiers | Available |
| Advisories known at a past date | OSV `published` dates | Available |
| Dependencies at a past date | deps.dev, for the release that was newest at the cutoff | Approximate: the requirements are historical, the resolved versions are today's |

## Why the historical list matters

Rebuilt top 2,000 compared with today's tracked list:

| Cutoff | Packages not in today's list |
| --- | --- |
| 2023-10-01 | 814 (41%) |
| 2024-10-01 | 685 (34%) |
| 2025-10-01 | 612 (31%) |

The nine cutoffs contain 3,072 distinct packages, 1,425 of them not tracked today. Testing only on today's list would leave out many of the packages that declined, so the history download has to cover the union. Scaling by repositories, expect roughly 18 to 25 hours of downloading.

## Steps

1. Freeze the nine historical top-2,000 lists and map each package to its GitHub repository. Report how many cannot be mapped (deleted or renamed repositories are themselves informative).
2. Label outcomes for every package and cutoff. This needs little data and gives the base rate: how many were abandoned within 12 months. Check there are enough positives before the large download.
3. Download history for the union of repositories, resumable, into its own lake prefix (`backtest/`), with a points budget that leaves the 30-minute refresh its allowance.
4. Make the score models take a cutoff date and run them nine times. A test asserts that no row dated on or after the cutoff is read.
5. Compute the baselines on the same packages and cutoffs.
6. Tune on the first five cutoffs only, freeze the weights, then report on the last four.

## Known limits, to state in the report

- Items deleted or force-pushed away since then cannot be recovered.
- Stars at a past date are expensive to rebuild for large repositories; the stars baseline may need event data or a sampled method.
- OpenSSF Scorecard at a past date depends on what its published history covers.
- About 1 in 10 of today's repositories was created after October 2023 and cannot appear in the early cutoffs.
- The dependency-risk and vulnerability terms were switched on in December 2026, after the formula was written but before any backtest was run. Results are reported with and without each.
