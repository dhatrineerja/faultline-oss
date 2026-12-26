---
title: How the score works
hide_title: true
---

```sql by_team
select
    case when bus_factor is null then 'Not enough recent commits to tell'
        when cast(bus_factor as double) <= 1 then 'One person behind half the commits'
        when cast(bus_factor as double) <= 3 then 'Two or three people'
        else 'Four or more people' end as team,
    case when bus_factor is null then 4 when cast(bus_factor as double) <= 1 then 1
        when cast(bus_factor as double) <= 3 then 2 else 3 end as sort,
    count(*) as packages, round(avg(cast(score as double)), 1) as average
from faultline.scores
where score is not null
group by 1, 2
order by 2
```

```sql by_release
select
    case when release_recency_days is null then 'No release found'
        when cast(release_recency_days as double) <= 90 then 'Released in the last 90 days'
        when cast(release_recency_days as double) <= 365 then 'Last release 3 to 12 months ago'
        else 'Last release over a year ago' end as released,
    case when release_recency_days is null then 4 when cast(release_recency_days as double) <= 90 then 1
        when cast(release_recency_days as double) <= 365 then 2 else 3 end as sort,
    count(*) as packages, round(avg(cast(score as double)), 1) as average
from faultline.scores
where score is not null
group by 1, 2
order by 2
```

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

## The recency score

Next to the health score, each package has a **recency score**: the average of two positions among the tracked packages, one for the last commit by a person and one for the last release. It looks at time and nothing else. On packages it had never seen, it clearly beat a random list, but it was not proven better than the health score, so warnings still use the health score. [How it was chosen and tested](/score/)

## Changes to the score

- **26 December 2026: recency score added** next to the health score. The health score did not change.

- **17 December 2026: open vulnerabilities added** as a penalty. Only the few packages with an unfixed advisory on their newest release moved, by 1 to 4 points.
- **17 December 2026: dependency risk added.** It was part of the formula from the start and was waiting for dependency data. Scores moved by about 11 points on average when it was switched on, without the projects themselves changing, so compare scores from before and after this date with care. The score without this measure is in the [data download](/data/) as `own_score`.

## What else is on the site

None of these change a score.

- **Search** matches your words against each package's name, description and keywords, then orders by match, health and how widely it is used. Each result says why it is there and lists cautions such as "archived on GitHub". It is keyword search, so it can miss a package whose description does not use your words. A written check of it is in the [repository](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/search-check.md).
- **Similar packages** are found by comparing what packages say about themselves. They may not be drop-in replacements.
- **Possibly stable** marks a package that is quiet but widely relied on, not archived and with no unfixed advisory that we know of. Its score is low because the score measures recent activity, and a finished package has little. This is a label for reading the score, not an adjustment to it.
- **Weakest link** shows the path to the dependency that adds the most risk to a package.
- **Licences worth checking** flags a permissively licensed package whose dependency tree includes GPL or AGPL code. It is read automatically from PyPI metadata and is not legal advice.
- **Trends** lists packages whose downloads are rising, packages released again after two or more years of silence, packages by launch year, and what happens to pull requests.
- **Check my project** and **For teams** run in your browser. The one step that sends anything out is the optional lookup of your pinned versions on OSV, and it only runs when you press the button. For teams also reads SBOM files, and its review record lists what was checked, on which date and in which files, next to the checks named in [recital 34 of the EU Cyber Resilience Act](https://eur-lex.europa.eu/eli/reg/2024/2847/oj). It covers part of two of the four, and it does not make a product compliant.

## What others switched to

[See all of them](/switches/), or look one up.

When a release of a package stops requiring one dependency and starts requiring another, that is a sign of a switch. Faultline looks for this in the last five years of releases of every package on PyPI, not only the 2,000 it tracks.

- **It counts publishers, not packages**, so a company with 200 packages counts once.
- **Only small changes count**: at most three dependencies dropped and three added. Bigger rewrites say little about what replaced what. Optional extras are ignored.
- **A suggestion has to stand out**: at least 5 publishers, at least 5% of those that dropped the package, and added at least 5 times as often as when any other dependency is dropped.
- **Only the main direction is shown.** If more publishers went from B back to A, the switch from A to B is left out. Something that nearly always came along with a stronger suggestion is left out too.
- **It can be wrong.** Two changes in one release may be unrelated, and dropping a package for something built into Python does not show up. In [a check against known switches](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/switch-check.md), 16 of 18 were found, and 1 of 4 packages that should have had no suggestion got one.

It is not part of the health score.

## Known biases

The score is built from judgement calls, so it is not neutral. These are the biases we know about, so you can allow for them.

**It scores small teams lower.** The score treats a package that one or two people look after as more fragile, and it also reads activity that is easier for bigger teams to keep up. That describes how a package is run, not whether those people are doing a good job, and many excellent packages are run by one person. The table is today's data, not a claim.

<DataTable data={by_team}>
  <Column id=team title="Who is behind the commits" />
  <Column id=packages />
  <Column id=average title="Average score" fmt="0.0" />
</DataTable>

**It scores finished packages lower.** The score measures recent activity, and a package that is complete has little. That is why some of the most widely used packages score low. The "possibly stable" label marks quiet packages that are widely relied on, not archived and have no unfixed advisory that we know of. It changes how a score is read and does not change the score.

<DataTable data={by_release}>
  <Column id=released title="Last release" />
  <Column id=packages />
  <Column id=average title="Average score" fmt="0.0" />
</DataTable>

**A score is a position among the tracked packages.** Each measure is a rank among about 2,000 popular packages, so a package can move without changing, because the others did.

**It only sees public activity on GitHub.** Work done in private, on mailing lists, on another host such as GitLab, or in a company's own tracker does not count. A package whose repository could not be matched is shown as not matched, not as unhealthy.

**The weights are judgement, not fitted.** They were written down on 1 November 2026, before any data was loaded, and have not changed since. Randomly shifting every weight by up to 30% changed the ranking very little (rank correlation of at least 0.99 in a check on 6 November), so the exact numbers matter less than which measures are included. Maintainer activity carries the most.

**It describes current maintenance; it is not a forecast.** The [backtest](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/backtest-results.md) compared it with simpler signals on nine past dates, with the rules fixed before any result existed. Warning about the riskiest 5% of packages, the score was right 24.8% of the time, against 9.3% for a random list, but "time since the last commit" was right 40.6% of the time. Packages the score would have recommended were abandoned within a year 2.9% of the time, against 9.3% of all packages. The dependency-risk part did not help, and among packages that still looked active every signal was weak. [Full results and limits](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/backtest-results.md).

## The forecast record

The backtest looked at the past. To test the score on time that has not happened yet, every signal's ranking is saved publicly at the start of each quarter and graded a year later, whatever it shows. [See the record](/record/)

## Statuses

- **Scored**: enough data. Confidence is "normal" with four or more measures, "low" with two or three.
- **Dormant**: no merge or release by a person in the last 90 days. Scored from what exists; silence is the finding. A finished, stable package can look dormant.
- **Not matched**: no GitHub repository could be loaded.

## Limits

- Scores support decisions. They do not replace a security review, and they are not a prediction for any one package.
- Maintainer concentration describes a package, never a ranking of people. No individual is named.
- Faultline covers the 2,000 most downloaded Python packages. Anything else is reported as not checked.
- Small projects with few pull requests are scored on fewer measures and swing more.

## Data credits

Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the PyPI and GitHub Advisory sources). Package scores by Faultline (Dhatri Neerja), CC BY 4.0. The download counts that pick the tracked packages come from the hugovk top-pypi-packages list (ClickHouse PyPI download counts). Dependency data now feeds the score; advisory data from OSV marks packages with unfixed advisories.
