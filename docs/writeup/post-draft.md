# I built a health score for 2,000 Python packages, then tested it. It didn't beat "when was the last commit?"

*Draft, 26 December 2026. Numbers are from [the backtest results](../evidence/backtest-results.md).*

Stars measure popularity, not whether anyone still looks after a package. So I built Faultline: a 0 to 100 health score for about 2,000 popular PyPI packages, made from eight public signals (maintainer activity, contributor retention, issue and pull request responsiveness, release recency, bus factor, dependency risk and open vulnerabilities). Everything is public: the formula, the weights, the scores (CC BY 4.0) and the code.

## The test

A score is easy to publish and easy to believe. So before looking at any result, I wrote down the rules:

- Recompute the score as it would have looked on nine past dates (quarterly, October 2023 to October 2025), using only data that existed then.
- "Abandoned" means archived on GitHub, marked Inactive on PyPI, or no release and no commit for 12 months.
- Tune on the first five dates, report only on the last four.
- Compare with simple signals: stars, time since last commit, time since last release, and OpenSSF Scorecard.
- Add stress tests for the weakness I already suspected: "no activity for a year" is nearly what the score and the simple signals read.

## What happened

Each signal warns about the riskiest 5% of packages. How often was the warning right?

| Signal | Right |
| --- | --- |
| A random list | 9.3% |
| Faultline v1 | 24.8% |
| Time since last release | 26.1% |
| Fewest stars | 27.6% |
| Time since last commit | 40.6% |

- The score beats chance by about 2.7 times.
- It does not beat the last commit, and the gap is larger than the uncertainty (95% intervals from resampling whole repositories).
- Packages the score would have recommended were abandoned within a year 2.9% of the time, against 9.3% of all packages. This is the result I would lean on.
- The dependency-risk term, the part that looks at what a package depends on, **hurt**: without it the score was right 37.8% of the time.
- Among packages that still looked alive, every signal was weak. The score got 7.6% (random 4.5%).
- For GitHub archiving specifically, the score was barely above random (2.0% against 1.3%).

## What I take from it

The score is a fair summary of how maintained a package looks today. It is not a forecast, and the site says so. I left it as published rather than swap in the weights that fit the past best. Changing a formula after seeing the answer makes the next test meaningless.

## So I tried a second score

If the last commit wins, why not use it? I tested each part of the score alone, then all 127 ways to combine them, on the older dates only. The best was also the simplest: the average of two ranks, last commit and last release.

A formula picked on some data looks good on that data. So I published the rules of one more test, then looked up what happened to packages that had been in none of the earlier ones:

| Signal | Unseen packages | Random sample of them |
| --- | --- | --- |
| A random list | 15.0% | 15.6% |
| Health score | not run | 29.1% |
| New recency score | 44.1% | 39.6% |
| Time since last release | 39.6% | 41.7% |
| Time since last commit | 46.6% | 41.6% |

It beat chance easily. Against the health score it looked better, but the 95% range of the difference ran from 3 points worse to 29 better, so by my own rule it did not pass. And "when was the last commit?" still did at least as well.

So the site shows both scores as different questions (how is it run, and how lately was it worked on), and warnings stay on the first one.

## The test I can't have fitted

From 1 January 2027, every signal's ranking is saved publicly at the start of each quarter and graded a year later, whatever it shows.

## What turned out useful

- **What others switched to.** When a release drops one dependency and adds another, that is a sign of a switch. Counting this over five years of PyPI releases found 16 of 18 known switches, and it catches new ones as they happen: 310 publishers went from httpx to httpx2 within a year. It also gave a suggestion to 1 of 4 packages that should have had none.
- **Checking your own list.** Paste a requirements file, or load an SBOM, and see what is archived, inactive, quiet or has an unfixed advisory. It runs in your browser.

## Limits

- Star counts are today's, because past counts can't be obtained.
- Scorecard has past scans for 58% of the packages.
- Only popular packages are covered.
- A low score means low recent activity. A finished, stable package can look dormant, so the site marks packages as "possibly stable" instead.

Code, data and the full tables: github.com/dhatrineerja/faultline-oss. The site: faultline-umber.vercel.app. Every step behind the second score: faultline-umber.vercel.app/score/.
