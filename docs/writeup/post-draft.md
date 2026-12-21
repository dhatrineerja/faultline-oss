# I built a health score for 2,000 Python packages, then tested it. It didn't beat "when was the last commit?"

*Draft, 21 December 2026. Numbers are from [the backtest results](../evidence/backtest-results.md).*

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

The score is a fair summary of how maintained a package looks today. It is not a forecast, and the site now says so. I kept v1 as published rather than swap in the weights that fit the past best (those reach 36.6%, still below the last commit). Changing the formula after seeing the answer would make the next test meaningless. A v2 would be tested on quarters that did not exist when it was fitted.

## Limits

- Star counts are today's, because past counts can't be obtained.
- Scorecard has past scans for 58% of the packages.
- Only popular packages are covered.
- A low score means low recent activity. A finished, stable package can look dormant, so the site marks packages as "possibly stable" instead.

Code, data and the full tables: github.com/dhatrineerja/faultline-oss. The site: faultline-umber.vercel.app.
