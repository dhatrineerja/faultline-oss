# The recency score (v2): how it was chosen, and what its test showed

26 December 2026. The rules were [published first](../rules/score-v2.md); the git history shows the order. The same story with charts is at [faultline-umber.vercel.app/score](https://faultline-umber.vercel.app/score/).

## In short

- **It clearly beats a random list** on packages it had never seen: 44.1% of its warnings were right, against 15.0%.
- **It is not proven better than the health score.** 39.6% against 29.1% in a sample of 900 repositories, but the 95% range of the difference is -3.4 to +28.9 points. The rule asked for a range entirely above zero.
- **It does not beat the last commit alone** (46.6%, or 41.6% in the sample).
- **So warnings stay on the health score**, and the recency score is shown as information with this result.

## Each step and where to check it

| Step | What was done | Evidence |
| --- | --- | --- |
| 1. The problem | v1 was right in 24.8% of its warnings; the last commit alone in 40.6% | [backtest-results.md](backtest-results.md) |
| 2. The parts | Each part alone, on the five older dates only | [score-v2-choice.json](score-v2-choice.json), `python -m faultline.evaluation.v2` |
| 3. The choice | 127 plain averages compared; last commit + last release came first and is the simplest | same file |
| 4. The rules | Formula, packages, sample and pass conditions, before any outcome was looked up | [score-v2.md](../rules/score-v2.md), [fresh_packages.csv](../../config/backtest/fresh_packages.csv) |
| 5. Test A | All unseen packages against chance and the simple signals | [score-v2-test-a.json](score-v2-test-a.json), `python -m faultline.evaluation.fresh_test a` |
| 6. Test B | A random 900 of those repositories against v1 | [score-v2-test-b.json](score-v2-test-b.json), `python -m faultline.evaluation.fresh_test b` |

## Test A: all unseen packages

2,509 repositories. Packages already abandoned at a date are left out, as in the backtest, which leaves 1,172 to 1,257 a date in 1,831 repositories. Averages over four dates in 2025. Ranges are 95%, from 2,000 resamples of whole repositories.

| Signal | Warnings that were right | 95% range | Recency score minus this one |
| --- | --- | --- | --- |
| Recency score | 44.1% | 37.2 to 53.6% | |
| Time since last commit | 46.6% | 38.2 to 55.1% | -11.3 to +8.4 points |
| Time since last release | 39.6% | 30.6 to 48.4% | -0.7 to +13.0 points |
| Random list | 15.0% | 13.6 to 16.6% | **+22.5 to +38.1 points** |

**Condition 2 passed.**

## Test B: against the health score

All 900 sampled repositories could be read. 669 of them had a package still going at one of the dates, 426 to 457 packages a date.

| Signal | Warnings that were right | 95% range | Recency score minus this one |
| --- | --- | --- | --- |
| Recency score | 39.6% | 29.4 to 55.4% | |
| Health score (v1) | 29.1% | 16.8 to 42.8% | **-3.4 to +28.9 points** |
| Time since last commit | 41.6% | 32.3 to 53.6% | -14.6 to +12.9 points |
| Time since last release | 41.7% | 27.0 to 57.5% | -11.3 to +13.0 points |
| Random list | 15.6% | 13.1 to 18.2% | +14.0 to +39.3 points |

By date (January, April, July, October 2025) the recency score was right 27%, 35%, 39% and 57% of the time, and the health score 23%, 43%, 22% and 29%. The health score was ahead in April.

**Condition 1 did not pass.** With about 22 warnings a date, only a very large difference could have. This says "not shown", not "no difference".

## Packages that still looked active

| Signal | Test A | Test B |
| --- | --- | --- |
| Recency score | 22.9% | 22.3% |
| Health score (v1) | not run | 15.9% |
| Time since last commit | 22.2% | 17.6% |
| Time since last release | 21.7% | 23.9% |
| Random list | 7.6% | 8.3% |

None of the simple signals is clearly better than another here.

## Packages scoring 60 or more

| Score | Test | Package-dates | Abandoned within a year | All packages |
| --- | --- | --- | --- | --- |
| Recency score | A | 2,333 | 5.0% | 15.0% |
| Recency score | B | 825 | 6.1% | 15.6% |
| Health score | B | 227 | 6.2% | 15.6% |

At the same line the two are equally safe, and the recency score puts more packages above it.

## Limits

- These packages rank below the ones on the site, down to place 6,000 by downloads, and come from the same years. Time that has not happened yet is tested by the [forecast record](../rules/forecast-record.md).
- "Abandoned" includes a year without a commit or release, which is close to what this score reads. Quiet packages tending to stay quiet is most of the result.
- There will be no second try on these packages with a changed formula.
