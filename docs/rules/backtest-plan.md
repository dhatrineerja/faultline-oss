# Backtest plan (Stage 6 preparation)

The question: if we had computed the Faultline score on a past date, would the lowest-scoring packages have been the ones that were abandoned in the following 12 months, and does it beat simpler signals?

The rules (outcome label, nine cutoffs, tuning split, baselines, 5% warning line) are locked in [definitions.md](definitions.md). This file is about how to run it. All figures were measured on 17 December 2026.

## What is feasible

| Need | Source | Status |
| --- | --- | --- |
| Top 2,000 packages as of each cutoff | ClickHouse public PyPI dataset (`pypi.pypi_downloads_per_day`, daily since 2016) | Free, no account, about 2 seconds per cutoff. BigQuery is not needed |
| Commits, pull requests, issues, releases back to October 2022 | GitHub GraphQL | About 3.3 million items for today's 1,647 repos (estimated from a random sample of 200): about 47,000 points, or 12 hours at 4,000 points an hour |
| Archived date (outcome) | GitHub `archivedAt` | Available |
| Release dates and the Inactive classifier at a past date | PyPI's JSON API, with ClickHouse's copy only for packages deleted since (that copy is missing the newest release of about 1 in 8 packages) | Available |
| Advisories known at a past date | OSV `published` dates | Available |
| Dependencies at a past date | The requirements declared by the release that was newest at the cutoff (PyPI), followed through the packages in that cutoff's list | Approximate: versions are not resolved |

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

## Results of steps 1 and 2 (17 December 2026)

Both are done. Lists: `config/backtest/packages.csv`. Labels: `python -m faultline.evaluation.labels`. "At risk" leaves out packages that already counted as abandoned on the cutoff date and the few that could not be checked.

| Cutoff | At risk | Abandoned within 12 months | Rate | Archived | Marked Inactive | No release or commit |
| --- | --- | --- | --- | --- | --- | --- |
| 2023-10-01 | 1,688 | 145 | 8.6% | 28 | 0 | 117 |
| 2024-01-01 | 1,664 | 142 | 8.5% | 7 | 4 | 131 |
| 2024-04-01 | 1,660 | 134 | 8.1% | 7 | 4 | 123 |
| 2024-07-01 | 1,654 | 154 | 9.3% | 12 | 5 | 137 |
| 2024-10-01 | 1,677 | 153 | 9.1% | 18 | 6 | 129 |
| 2025-01-01 | 1,658 | 144 | 8.7% | 19 | 1 | 124 |
| 2025-04-01 | 1,641 | 154 | 9.4% | 10 | 1 | 143 |
| 2025-07-01 | 1,652 | 167 | 10.1% | 29 | 0 | 138 |
| 2025-10-01 | 1,666 | 152 | 9.1% | 19 | 0 | 133 |

There are enough positive cases at every cutoff to run the test. Most are the "no release and no commit" kind, so last-commit and release recency will be strong baselines; results should also be reported for the archived and Inactive cases on their own. Cutoffs are a quarter apart with 12-month windows, so they overlap and are not independent samples.

## How step 4 works

`python -m faultline.evaluation.scores --sync` builds, for each cutoff, a copy of the lake as it would have looked that morning (`evaluation/snapshot.py`) and runs the same dbt models that produce the live score on it. No score logic is duplicated. A test adds future pull requests, merges, replies, commits, releases and an archive date to the input and asserts that the snapshot does not change.

## Two measures fixed on 17 December 2026, before any results existed

**OpenSSF Scorecard baseline.** For each at-risk package at each of the four reporting cutoffs we ask Scorecard's API for its scan of one of the repository's 15 newest commits before the cutoff, and use the first scan that was itself run before the cutoff (`evaluation/scorecard.py`). A lower score is more worrying. Scorecard has no scan for many packages, so it gets its own table: every signal measured again on only the packages that have one, with the coverage stated.

**Lead time.** For each abandoned package that appears on a signal's warning list at one or more reporting cutoffs: the time from the first of those cutoffs to the day the package counts as abandoned, which is its archive date, its first release marked Inactive, or 12 months after its last release or commit by a person. Reported as the median in months, next to the number of packages it is based on.

**Second test: did recommended packages stay healthy?** A package counts as recommended at a cutoff if its published v1 score then was 60 or more and it had none of the search page's cautions that can be known for a past date: dormant, no release in two years, or an unfixed advisory. Reported as the share of recommended packages abandoned within 12 months, next to the same share for all at-risk packages, pooled over the four reporting cutoffs.

**How sure we are.** Every signal's warning accuracy is reported with a 95% interval from 2,000 bootstrap resamples of whole repositories (all cutoffs of a repository are drawn together, because they are not independent). The headline comparison is precision at the 5% warning line, on the four reporting cutoffs. Faultline v1 is called better than a signal only if the 95% interval of the paired difference (v1 minus the signal) lies entirely above zero, worse only if it lies entirely below, and otherwise "too close to call". This rule was fixed on 17 December 2026, before any results existed.

**Two stress tests, added on 18 December 2026 before any results existed.** The outcome "abandoned" includes "no release and no commit for a year", and the score and the baselines read release and commit activity, so a signal can look good by restating the label. The report therefore also gives (1) every signal on only the packages that looked alive at the cutoff, meaning a commit by a person or a release in the 90 days before it, and (2) every signal against each outcome on its own: archived, marked Inactive, and silent. Archived and Inactive are decisions by a person, not counts of quiet. The 5% warning budget is applied to each subset. These are reported next to the main table and do not replace it. A signal that wins the main table and loses the "looked alive" test is mostly reading the label.

## Known limits, to state in the report

- Whether a commenter counted as a maintainer is GitHub's answer today; past roles are not available.
- Whether a release is yanked is PyPI's answer today.
- Items deleted or force-pushed away since then cannot be recovered.
- Stars at a past date cannot be obtained (GitHub does not list other repositories' stargazers, and the public event archive has multi-year gaps), so the stars baseline uses today's count. That includes stars given after each cutoff and, if anything, flatters the baseline.
- OpenSSF Scorecard at a past date exists only for packages and commits it happened to scan; its comparison is on that subset.
- About 1 in 10 of today's repositories was created after October 2023 and cannot appear in the early cutoffs.
- The dependency-risk and vulnerability terms were switched on in December 2026, after the formula was written but before any backtest was run. Results are reported with and without each.
