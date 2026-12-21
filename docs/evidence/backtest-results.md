# Backtest results (21 December 2026)

Run once, with the rules in [the backtest plan](../rules/backtest-plan.md) fixed beforehand. Nothing in the method was changed after the numbers were seen. The raw output is below the reading.

## What this says, in plain words

- **The score describes current maintenance. It does not forecast better than a simple check of the last commit.** Warning about the riskiest 5% of packages, Faultline v1 was right 24.8% of the time, against 9.3% for a random list and 40.6% for "time since last commit". The difference from the commit signal is larger than the uncertainty.
- **v1 is clearly better than random**, and about level with time since last release, stars and OpenSSF Scorecard (all too close to call).
- **Packages v1 would have recommended stayed healthy**: 2.9% were abandoned within 12 months, against 9.3% of all packages.
- **The dependency-risk term did not help.** Without it v1 was right 37.8% of the time, against 24.8%. The vulnerability term, which only subtracts, changed nothing.
- **Among packages that still looked alive, every signal is weak** (v1 7.6%, random 4.5%, stars 14.2%). For GitHub archiving, v1 is barely above random (2.0% against 1.3%). The "marked Inactive" outcome has 2 cases and shows nothing.
- **Most of the apparent skill comes from the outcome itself**: "no release or commit for a year" is close to what the score and the simple signals read. That is why the stress tests exist.
- **Tuned weights** (fitted on the first five cutoffs only) reach 36.6%, still below the last-commit signal. They shrink bus factor from 10 to 2.5. They are a finding, not a new formula: v1 stays the published score, and any v2 would have to be tested on quarters that did not exist when it was fitted.

Limits: stars are today's count, because past counts cannot be obtained; Scorecard covers 58% of packages; the intervals come from resampling repositories, not from independent trials.

## Raw output

Reported on 4 cutoffs, 2025-01-01 to 2025-10-01. Weights were tuned on the five earlier cutoffs only. Each signal warns about its most worrying 5% of packages.

A random warning list would be right 9.3% of the time.

| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |
| --- | --- | --- | --- |
| Faultline (v1, as published) | 24.8% | 13.3% | 0.217 |
| Faultline (tuned weights) | 36.6% | 19.5% | 0.291 |
| Faultline v1 without dependency risk | 37.8% | 20.2% | 0.293 |
| Faultline v1 without vulnerabilities | 24.8% | 13.3% | 0.217 |
| Time since last commit | 40.6% | 21.8% | 0.310 |
| Time since last release | 26.1% | 14.0% | 0.215 |
| Fewest stars (today's count) | 27.6% | 14.9% | 0.213 |

## How sure we are

95% intervals from resampling whole repositories. Faultline (v1) is called better or worse than a signal only if the interval for the difference in warnings that were right does not include zero.

| Signal | Warnings that were right | Faultline v1 minus this signal | Verdict |
| --- | --- | --- | --- |
| Faultline (v1, as published) | 18.9% to 30.7% | | |
| Faultline (tuned weights) | 29.7% to 43.9% | -19.2 to -5.5 points | Faultline is worse |
| Faultline v1 without dependency risk | 30.4% to 44.5% | -20.6 to -5.3 points | Faultline is worse |
| Faultline v1 without vulnerabilities | 18.9% to 30.7% | +0.0 to +0.0 points | too close to call |
| Time since last commit | 33.7% to 47.0% | -23.0 to -8.6 points | Faultline is worse |
| Time since last release | 16.9% to 39.9% | -16.8 to +8.9 points | too close to call |
| Fewest stars (today's count) | 21.0% to 35.3% | -11.9 to +4.9 points | too close to call |

## Each cutoff, warnings that were right

| Signal | 2025-01-01 | 2025-04-01 | 2025-07-01 | 2025-10-01 |
| --- | --- | --- | --- | --- |
| Faultline (v1, as published) | 24.1% | 29.3% | 27.7% | 18.1% |
| Faultline (tuned weights) | 32.5% | 37.8% | 43.4% | 32.5% |
| Faultline v1 without dependency risk | 33.7% | 37.8% | 43.4% | 36.1% |
| Faultline v1 without vulnerabilities | 24.1% | 29.3% | 27.7% | 18.1% |
| Time since last commit | 42.2% | 44.3% | 42.2% | 33.7% |
| Time since last release | 23.5% | 26.8% | 27.7% | 26.5% |
| Fewest stars (today's count) | 32.5% | 31.2% | 26.2% | 20.5% |

## How far ahead

For each abandoned package that was on a warning list: the time from the first cutoff that warned about it to the day it was abandoned (archived, marked Inactive, or 12 months after its last release or commit).

| Signal | Abandoned packages warned about | Median months ahead |
| --- | --- | --- |
| Faultline (v1, as published) | 56 | 6.4 |
| Faultline (tuned weights) | 77 | 7.0 |
| Faultline v1 without dependency risk | 77 | 6.9 |
| Faultline v1 without vulnerabilities | 56 | 6.4 |
| Time since last commit | 107 | 2.3 |
| Time since last release | 50 | 8.0 |
| Fewest stars (today's count) | 47 | 9.0 |

## Against OpenSSF Scorecard

Scorecard published a scan from before the cutoff for 58% of the packages. Every signal is measured again on those packages only. A random warning list would be right 10.5% of the time here.

| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |
| --- | --- | --- | --- |
| OpenSSF Scorecard | 26.7% | 12.7% | 0.219 |
| Faultline (v1, as published) | 22.8% | 10.9% | 0.211 |
| Faultline (tuned weights) | 35.2% | 16.9% | 0.294 |
| Faultline v1 without dependency risk | 36.6% | 17.4% | 0.306 |
| Faultline v1 without vulnerabilities | 22.8% | 10.9% | 0.211 |
| Time since last commit | 42.8% | 20.4% | 0.339 |
| Time since last release | 33.4% | 15.7% | 0.268 |
| Fewest stars (today's count) | 28.6% | 14.0% | 0.261 |

## Stress tests

The outcome "abandoned" includes no release and no commit for a year, which is close to what the score and the simple baselines read. These two views remove that advantage.

### Only packages that looked alive at the cutoff

Packages with a commit by a person or a release in the 90 days before the cutoff. About 1,310 packages per cutoff, 237 abandoned in all. A random warning list would be right 4.5% of the time.

| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |
| --- | --- | --- | --- |
| Faultline (v1, as published) | 7.6% | 8.6% | 0.073 |
| Faultline (tuned weights) | 7.6% | 8.4% | 0.082 |
| Faultline v1 without dependency risk | 7.2% | 8.0% | 0.086 |
| Faultline v1 without vulnerabilities | 7.6% | 8.6% | 0.073 |
| Time since last commit | 10.1% | 11.0% | 0.096 |
| Time since last release | 11.4% | 12.8% | 0.086 |
| Fewest stars (today's count) | 14.2% | 16.1% | 0.110 |

### Outcome: Archived on GitHub

77 abandoned packages across the four cutoffs, compared with the packages that stayed healthy. A random warning list would be right 1.3% of the time.

| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |
| --- | --- | --- | --- |
| Faultline (v1, as published) | 2.0% | 7.0% | 0.019 |
| Faultline (tuned weights) | 2.0% | 7.0% | 0.019 |
| Faultline v1 without dependency risk | 1.6% | 5.7% | 0.014 |
| Faultline v1 without vulnerabilities | 2.0% | 7.0% | 0.019 |
| Time since last commit | 2.3% | 9.9% | 0.023 |
| Time since last release | 0.6% | 2.6% | 0.013 |
| Fewest stars (today's count) | 2.2% | 9.2% | 0.029 |

### Outcome: Marked Inactive on PyPI

2 abandoned packages across the four cutoffs, compared with the packages that stayed healthy. A random warning list would be right 0.1% of the time.

| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |
| --- | --- | --- | --- |
| Faultline (v1, as published) | 0.0% | 0.0% | 0.001 |
| Faultline (tuned weights) | 0.0% | 0.0% | 0.001 |
| Faultline v1 without dependency risk | 0.0% | 0.0% | 0.001 |
| Faultline v1 without vulnerabilities | 0.0% | 0.0% | 0.001 |
| Time since last commit | 0.0% | 0.0% | 0.001 |
| Time since last release | 0.7% | 50.0% | 0.013 |
| Fewest stars (today's count) | 0.0% | 0.0% | 0.001 |

### Outcome: No release or commit for the year

538 abandoned packages across the four cutoffs, compared with the packages that stayed healthy. A random warning list would be right 8.2% of the time.

| Signal | Warnings that were right | Abandoned packages caught | PR-AUC |
| --- | --- | --- | --- |
| Faultline (v1, as published) | 23.2% | 14.1% | 0.215 |
| Faultline (tuned weights) | 35.5% | 21.5% | 0.299 |
| Faultline v1 without dependency risk | 37.0% | 22.5% | 0.305 |
| Faultline v1 without vulnerabilities | 23.2% | 14.1% | 0.215 |
| Time since last commit | 39.9% | 24.3% | 0.315 |
| Time since last release | 26.0% | 15.8% | 0.218 |
| Fewest stars (today's count) | 26.5% | 16.2% | 0.199 |

## Did recommended packages stay healthy?

| | Package-dates | Abandoned within 12 months |
| --- | --- | --- |
| Would have been recommended | 1,777 | 2.9% |
| All packages | 6,617 | 9.3% |

## Tuned weights

| Part | v1 | Tuned |
| --- | --- | --- |
| maintainer_activity | 20 | 24.3 |
| contributor_retention | 15 | 17.5 |
| responsiveness | 15 | 21.4 |
| pr_flow | 10 | 12.5 |
| release_recency | 10 | 16.2 |
| bus_factor | 10 | 2.5 |
| dependency_risk | 15 | 2.8 |
| open_vulnerabilities | 5 | 2.7 |

Cutoffs are a quarter apart with 12-month outcome windows, so they overlap and are not independent samples. Known limits are listed in docs/rules/backtest-plan.md.
