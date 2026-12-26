# Score version 2: the choice, and the test it has to pass

**Result, 26 December 2026: condition 2 passed, condition 1 did not.** Warnings stay on the health score. See [the results](../evidence/score-v2.md). Everything below is as it was before the result.

Written 26 December 2026, before any outcome was looked up for the packages used in the test below. The git history shows the order.

**Changed on 26 December 2026, before any test result was read: both scores stay.** The owner decided to show two scores instead of replacing one with the other.

- **Health score**: version 1, unchanged. How the project is run: people, replies, pull requests, releases, dependencies.
- **Recency score**: version 2 below. How recently it was worked on, and nothing else.

The formula and both tests are unchanged. What the tests now decide is which score is used for warnings. If v2 passes both conditions, the "low activity" warning is based on the recency score. If it does not, the warning stays on the health score, and the recency score is shown with its test result or not at all. "V2 replaces v1" below is to be read that way.

## Why a second version

The [backtest](../evidence/backtest-results.md) showed two problems with version 1. It was right in 24.8% of its warnings, while "days since a person last committed" alone was right in 40.6%. And its dependency-risk part made it worse.

## How the choice was made

Only the five older dates set aside for tuning were used (October 2023 to October 2024). All figures can be reproduced with `python -m faultline.evaluation.v2` and are in [score-v2-choice.json](../evidence/score-v2-choice.json).

**Step 1: every part on its own.** Each part ranks the packages and warns about its worst 5%. A random list is right 8.7% of the time.

| Part | Weight in v1 | Warnings that were right | Could not be measured |
| --- | --- | --- | --- |
| Last commit by a person | not in v1 | 40.7% | 1% of packages |
| Last release | 10 | 37.9% | 0% |
| Maintainer activity | 20 | 22.0% | 0% |
| Contributor retention | 15 | 9.4% | 50% |
| Bus factor | 10 | 7.6% | 11% |
| Dependency risk | 15 | 7.4% | 5% |
| Responsiveness | 15 | 1.2% | 56% |
| PR flow | 10 | 1.2% | 58% |

So 65 of v1's 100 points went to five parts that rank no better than chance here. (The remaining 5 points, open vulnerabilities, changed nothing.) These parts may still describe a project well. They do not tell which packages go quiet.

**Step 2: every combination.** All 127 combinations of the seven parts other than dependency risk were compared as plain averages, with no weights to fit. They were ordered by area under the precision-recall curve, the measure the backtest already used for tuning.

| Combination | Area | Warnings that were right | Among packages that still looked active |
| --- | --- | --- | --- |
| **Last commit + last release** | **0.339** | **42.4%** | **19.6%** |
| ... + maintainer activity | 0.334 | 43.4% | 14.9% |
| ... + responsiveness | 0.334 | 42.4% | 19.0% |
| All seven | 0.319 | 41.5% | 10.4% |
| Last commit alone | 0.321 | 40.7% | 11.5% |
| Version 1 | 0.197 | 25.4% | 6.9% |

The first few are close together, so the order between them could be luck. The simplest of them is also first, so it is the choice.

## The formula

> **Score v2 = the average of two ranks from 0 to 100 among the tracked packages: how recently a person committed to the repository, and how recently the package released on PyPI.** If only one is known, that one is used and the score is marked low confidence. If neither is known there is no score.

- 100 is the most recent and 0 the longest ago. The two count equally. There is no other number to choose.
- Commits by bots do not count. The last commit is ranked across repositories, the last release across packages, as in v1. Yanked releases do not count.
- Everything that leaves the score stays on the package page as a fact: people who merge and release, response time, pull requests, how few people make half the commits, the weakest link, and unfixed advisories.

## The test

The tuning dates cannot prove a formula that was picked on them, and the four reporting dates have already been read. So v2 is tested on **packages the backtest never used**: at each of the four reporting dates, the packages ranked below the backtest's list, down to place 6,000 by downloads, leaving out every package and repository that appears anywhere in the backtest. That gives about 1,700 packages a date, in 2,509 repositories ([list](../../config/backtest/fresh_packages.csv)). They are labelled with the [same rule](definitions.md). Ranks are computed among the backtest's list for that date together with the new packages.

- **Test A, all of them:** v2 against a random list, last commit alone and last release alone.
- **Test B, a random sample of 900 of those repositories** (drawn with a fixed seed): v2 against v1. Version 1 needs the full history of every repository, which is too slow to download for all of them.

Each signal warns about its worst 5%. Intervals are 95%, from 2,000 resamples of whole repositories. If fewer than 900 repositories can be read, the ones that could are used and the number is stated.

**V2 replaces v1 only if both are true:**

1. in test B its warnings are right more often than v1's, and the interval for the difference is entirely above zero;
2. in test A its warnings are right more often than a random list's, and the interval for the difference is entirely above zero.

Otherwise v1 stays. Either way the result is published in full, including:

- whether v2 beats last commit alone, overall and among packages that still looked active. If it does not, that is stated next to the score;
- how many packages scoring 60 or more were abandoned, for v1 and v2.

The formula will not be changed after the test is read. If it fails, there is no second try on these packages.

## What it cannot do

- These are less downloaded packages than the 2,000 on the site, from the same years. The test shows whether the choice carries over to other packages, not to a later time. The [forecast record](forecast-record.md) tests that.
- "Abandoned" includes a year without a commit or a release, which is close to what v2 reads. A good result means that quiet packages tend to stay quiet. It does not mean the score knows why.
- A finished package that needs no changes scores low, more so than in v1. The "possibly stable" label stays for that reason.
- One small commit or release raises the score.
