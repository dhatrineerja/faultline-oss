# Faultline

**How healthy is that open-source package, and what is it standing on?**

Stars measure popularity. Faultline measures whether a package is being looked after: who is still merging, whether contributors stay, how quickly people get a reply, how recently it shipped, and how healthy the packages underneath it are.

**[See it live](https://faultline-umber.vercel.app)** &nbsp;·&nbsp; [Look up a package](https://faultline-umber.vercel.app/packages/) &nbsp;·&nbsp; [Download the scores](https://huggingface.co/datasets/dhatrineerja/faultline-scores) &nbsp;·&nbsp; [How the score works](https://faultline-umber.vercel.app/about/)

## What you can do with it

- **Check a package before you adopt it.** Every one of about 2,000 popular PyPI packages has a 0 to 100 health score, broken down into the measures behind it. For example, [`requests`](https://faultline-umber.vercel.app/packages/requests/).
- **Find a package for a job.** [Search](https://faultline-umber.vercel.app/search/) describes what each result matches and what to be careful about, such as an archived project.
- **Follow a package without an account.** Every package page has a feed that reports when it is archived, marked inactive, gets an unfixed advisory, or releases again after a long silence.
- **Keep a list.** [My packages](https://faultline-umber.vercel.app/my/) shows what changed since you last looked. The list stays in your browser; signing in with GitHub is optional and only makes it follow you to other devices. [What is stored](https://faultline-umber.vercel.app/privacy/).
- **Check your own project.** Paste a `requirements.txt` into [Check my project](https://faultline-umber.vercel.app/check/), or give [For teams](https://faultline-umber.vercel.app/teams/) a GitHub organisation, your dependency files or an SBOM (CycloneDX or SPDX JSON) for one report across all your repos, with a dependency map, a PDF and a dated record of what was and was not checked. It runs in your browser and nothing you paste is uploaded.
- **Keep watching.** A [GitHub Action](docs/action.md) checks your dependency files on every pull request and reports packages worth a look, optionally to Slack or Discord. It reports only, unless you ask it to fail.
- **See what it depends on**, with the weakest dependencies first, and the path to the weakest link of all.
- **See what others switched to.** For packages people are leaving, the page shows what they moved to, counted from the release history of every package on PyPI. Look one up on [the switches page](https://faultline-umber.vercel.app/switches/). [How well it works](docs/evidence/switch-check.md).
- **See who depends on it**, and how critical it is to the rest of the ecosystem.
- **Find packages that could use support**, on the [needs support](https://faultline-umber.vercel.app/needs-support/) page, and see what is moving on the [trends](https://faultline-umber.vercel.app/trends/) page.
- **Use the data.** Scores are published as CSV and Parquet under CC BY 4.0.

## The score

| Measure | Weight | What it looks at |
| --- | --- | --- |
| Maintainer activity | 20% | People who merged a pull request or published a release in the last 90 days |
| Contributor retention | 15% | How many of the previous quarter's contributors came back |
| Responsiveness | 15% | Median time to a first reply from a maintainer |
| Dependency risk | 15% | The weakest package in its dependency tree, counting less with each step down |
| Pull request flow | 10% | Share of pull requests merged or closed within 30 days |
| Release recency | 10% | Days since the last PyPI release |
| Maintainer concentration | 10% | How few people make half of the commits |
| Open vulnerabilities | 5% | A penalty when the newest release has an unfixed advisory |

The weights and definitions were committed before any data was looked at. Every change since is in the [changelog](docs/rules/definitions.md#changelog).

A low score means low recent activity, or that a package may need support. It is not a judgement of any person, and a finished, stable package can score low.

## Does it work?

**Partly. The score describes current maintenance well enough to beat chance, but it does not forecast better than a simple check of the last commit.** The test: compute the score as it would have been on nine past dates, then check which packages were abandoned in the year that followed, and compare against simpler signals. Warning about the riskiest 5% of packages:

| Signal | Warnings that were right |
| --- | --- |
| A random list | 9.3% |
| Faultline v1 | 24.8% |
| Time since last release | 26.1% |
| Fewest stars | 27.6% |
| Time since last commit | 40.6% |

- Packages v1 would have recommended were abandoned within a year 2.9% of the time, against 9.3% of all packages.
- The dependency-risk part of the score did not help: without it v1 scored 37.8%.
- Among packages that still looked active, every signal is weak.

All tables, the stress tests and the limits are in [the full results](docs/evidence/backtest-results.md). The rules were fixed before the run, in [the backtest plan](docs/rules/backtest-plan.md).

### A second score, and its test

Because "time since last commit" won, each package now also has a **recency score**: the average of its last-commit rank and its last-release rank. It was chosen on the older dates, then tested once on packages that were in none of the earlier tests, with the rules published first:

| Signal | Unseen packages (2,509 repositories) | Random sample (900 repositories) |
| --- | --- | --- |
| A random list | 15.0% | 15.6% |
| Health score (v1) | not run | 29.1% |
| Recency score (v2) | 44.1% | 39.6% |
| Time since last release | 39.6% | 41.7% |
| Time since last commit | 46.6% | 41.6% |

It clearly beats chance. It is **not proven** better than the health score (95% range of the difference: 3 points worse to 29 better) and does not beat the last commit alone. By the rule set in advance, warnings stay on the health score and the recency score is shown as information. [Every step, with charts](https://faultline-umber.vercel.app/score/) and [the write-up](docs/evidence/score-v2.md).

**Next test:** from 1 January 2027, every signal's ranking is saved in this repository at the start of each quarter and graded a year later, whatever it shows. The rules are in [the forecast record](docs/rules/forecast-record.md).

## Related work

Faultline is built on some of these and overlaps with others. If one of them answers your question, use it.

| Project | The question it answers | How Faultline differs |
| --- | --- | --- |
| [OpenSSF Scorecard](https://scorecard.dev) | Does this repository follow good security practices? | Faultline asks whether the project is still being looked after. Scorecard is one of the baselines in the backtest |
| [deps.dev](https://deps.dev) | What does this package depend on, under which licences, with which advisories? | Faultline takes its dependency graph from deps.dev and adds how healthy each dependency is |
| [ecosyste.ms](https://ecosyste.ms) | What is known about packages and repositories across many registries? | Much broader. Faultline covers about 2,000 PyPI packages and combines their signals into one score that can be tested |
| [OSV](https://osv.dev) | Which versions have known vulnerabilities? | Faultline uses OSV as one input. A package can have no known vulnerability and no one looking after it |
| [CHAOSS](https://chaoss.community) | How should open source community health be measured? | CHAOSS defines metrics and builds tools to compute them. Several Faultline measures are versions of theirs |
| [Libraries.io SourceRank](https://libraries.io) | How established and well packaged is this project? | SourceRank leans on popularity and packaging. Faultline does not score popularity |
| [pkg-health-mcp](https://github.com/orcsnren/pkg-health-mcp) | How well maintained is this package? An assistant connector, a command-line tool and a GitHub Action | The closest free tool. Its formula is public too, and it covers npm. Faultline adds a published test of the score, the downloadable data and what others switched to |
| [Aikido Package Health](https://www.aikido.dev/blog/introducing-aikido-package-health), [Snyk](https://security.snyk.io), [Socket](https://docs.socket.dev/docs/package-scores) | Package scores from security companies, including PyPI | They look at security much more closely than Faultline does. Socket documents its weights; we did not find weights for Aikido or Snyk, or accuracy figures for any of the three |
| [Commit](https://getcommit.dev/blog/dependency-risk-scoring-tools/) | A free command-line tool that scores the packages in a lockfile | Reads publisher count, release history, age and downloads. Faultline adds maintainer activity and a published test |
| Research: [Miller et al., ICSE 2025](https://cmustrudel.github.io/papers/icse2025abandonment.pdf) and [Abandabot](https://www.cs.cmu.edu/~ckaestne/pdf/icse26_abandabot.pdf) (npm), [Xu et al. 2025](https://arxiv.org/html/2507.21678v2), [MALTA](https://arxiv.org/html/2603.10265), [forecasting the Scorecard Maintained score for PyPI](https://arxiv.org/html/2601.18344v1) | How common is abandonment, and can it be predicted or measured? | These are studies, not tools you can look a package up in. Faultline's backtest is a small, pre-registered version of the same question on PyPI, reported with its misses. It is not the first test of the idea |

*What is new here is narrow: a test whose rules were fixed before the results and whose unflattering result is published, what other projects switched to, counted across all of PyPI, and a company report that never uploads your files. Public formulas and GitHub Actions exist elsewhere. Checked in December 2026 by reading the pages linked above. It is not a full survey, so please tell us what is missing.*

## How it works

The full diagram, including the backtest path, is in [docs/architecture.md](docs/architecture.md).

```text
GitHub, PyPI, deps.dev, OSV
        |   GitHub Actions: activity about every 30 minutes, dependencies and advisories weekly
        v
Parquet files on Hugging Face          the source of truth (private: it contains usernames)
        |   dbt on DuckDB, with data tests that must pass
        |   NetworkX for PageRank criticality
        v
Scores (public dataset)  +  static site (Evidence, on Vercel)
```

There is no server and no database to keep running, and the whole thing costs $0 on free tiers.

## Where things are

| Folder | What is in it |
| --- | --- |
| [src/faultline/ingestion/](src/faultline/ingestion/) | Jobs that fetch data from GitHub, PyPI, deps.dev and OSV |
| [transform/](transform/) | The dbt models that compute the score, and their tests |
| [src/faultline/graph_compute/](src/faultline/graph_compute/) | Criticality ranking |
| [src/faultline/evaluation/](src/faultline/evaluation/) | The backtest |
| [dashboard/](dashboard/) | The website |
| [ops/](ops/) | Publishing, checks and the [runbook](ops/runbook.md) |
| [config/](config/) | The tracked packages and the versioned score formula |
| [docs/rules/](docs/rules/) | Definitions, data licences, graph model, backtest plan |

## Run it locally

Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev,pipeline,transform,graph]"
pytest
```

That is enough to run the tests. Running the pipeline itself needs a GitHub token and a Hugging Face dataset of your own; copy `.env.example` to `.env` and see the [runbook](ops/runbook.md).

## Roadmap

- [x] Data pipeline, refreshed about every 30 minutes, with alerts
- [x] Health score and public dataset
- [x] Dependency graph, dependency risk and criticality
- [x] Website
- [x] Backtest against past abandonments
- [x] Search and recommendation: "find me a healthy package that does X"
- [x] A second score, tested on unseen packages
- [ ] First graded forecast list (January 2028)

The full plan is in [PLAN.md](PLAN.md).

## Licence

Code: [Apache 2.0](LICENSE). Package scores by Faultline (Dhatri Neerja), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with attribution to the upstream sources listed in [data-licence.md](docs/rules/data-licence.md). The raw data contains GitHub usernames and is not published.
