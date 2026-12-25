---
title: Forecast record
hide_title: true
---

# The forecast record

Testing a score on the past has a weakness: once you know the answers, you can fit the score to them. So at the start of each quarter Faultline saves how every signal ranks the tracked packages, in public, and grades it a year later.

```sql lists
select strftime(cast(locked_on as date), '%d %b %Y') as day,
    case state when 'graded' then 'Graded' when 'waiting' then 'Locked, waiting' else 'Due' end as state,
    case when state = 'due' then null else cast(packages as integer) end as packages,
    strftime(cast(grade_after as date), '%d %b %Y') as graded_from,
    try_cast(cast(v1_right as varchar) as double) as v1_right,
    try_cast(cast(last_commit_right as varchar) as double) as last_commit_right,
    try_cast(cast(random_right as varchar) as double) as random_right
from faultline.record
order by cast(locked_on as date) desc
```

<DataTable data={lists} rows=all>
  <Column id=day title="List of" />
  <Column id=state title="State" />
  <Column id=packages title="Packages" fmt="#,##0" />
  <Column id=graded_from title="Graded after" />
  <Column id=v1_right title="Score: warnings right" fmt="0.0%" />
  <Column id=last_commit_right title="Last commit: warnings right" fmt="0.0%" />
  <Column id=random_right title="Random list" fmt="0.0%" />
</DataTable>

## How it works

- **Eight rankings are saved**: version 1 and version 2 of the score, three experimental versions, and three simple signals: GitHub stars, days since the last release, and days since the last commit, which beat the score in the [backtest](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/backtest-results.md).
- **A warning** is a package in the most worrying 5% of a ranking. It was right if the package was archived, marked inactive, or had no release and no commit by a person in the following year.
- **Nothing is edited.** The lists are committed to the [public repository](https://github.com/dhatrineerja/faultline-oss/tree/main/docs/record) with their date and a fingerprint of the file.
- **What would change the score** was also written down in advance. [The full rules](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/rules/forecast-record.md)

A place on a list is not a statement that a package will be abandoned. In the backtest, about three of every four of the score's warnings were wrong. The lists test the score, not anyone's project.
