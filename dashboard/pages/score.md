---
title: Two scores, and why
hide_title: true
---

# Two scores, and why

Every package has two scores from 0 to 100. They answer different questions, so they can disagree, and that is useful.

| | Health score | Recency score |
| --- | --- | --- |
| The question | How is this project run? | How recently did a person work on it? |
| Made from | Eight measures: people, replies, pull requests, releases, dependencies and more | Two: the last commit by a person and the last release |
| Good for | Understanding a package before you rely on it | Spotting a package that has gone quiet |
| Weak at | Telling which packages will be abandoned | Everything except time. A finished package scores low |

<div class="fl-call">

**Reading them together.** High and high: active, and run by a team that keeps up. Low health, high recency: worked on lately, but held back by something else, such as few people, slow replies or a weak dependency. Low and low: quiet. It may be finished, so check whether it is marked "possibly stable".

</div>

## Why there is a second score

We tested the health score on the past and it lost to something simpler. When it warned about a package, it was right 24.8% of the time. Counting the days since the last commit was right 40.6% of the time. [The full test](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/backtest-results.md)

So we looked for what actually tells which packages go quiet. Below is every step, in order.

```sql parts
select name, value from faultline.score_evidence where step = 'parts' order by value desc
```

```sql sets
select upper(name[1]) || name[2:] as name, value from faultline.score_evidence where step = 'sets' order by value desc
```

```sql test_a
select name, value, low, high from faultline.score_evidence where step = 'test_a' and name <> 'Random list' order by value desc
```

```sql test_a_active
select name, value, low, high from faultline.score_evidence where step = 'test_a_active' and name <> 'Random list' order by value desc
```

```sql test_b
select name, value, low, high from faultline.score_evidence where step = 'test_b' and name <> 'Random list' order by value desc
```

```sql chance
select max(value) filter (where step = 'test_a') as a, max(value) filter (where step = 'test_a_active') as a_active,
    max(value) filter (where step = 'test_b') as b
from faultline.score_evidence where name = 'Random list'
```

## Step 1: test each part alone

We took five past dates and let each part warn about its worst 5% of packages. Then we checked which of those packages were abandoned within a year: archived, marked inactive, or without a release or a commit by a person.

<Bars data={parts} chance={0.0873} highlight={['last commit', 'last release']} caption="Share of warnings that were right, each part on its own" />

Only three parts beat a random list by much. The other five make up 65 of the health score's 100 points. They still describe how a project is run, which is why they stay in the health score. They just do not tell you which package goes quiet.

## Step 2: try every combination

There are 127 ways to combine the seven parts other than dependency risk. We tried them all as plain averages, with no weights to tune. The chart shows the best eight and, for comparison, all seven parts, the last commit alone and the health score.

<Bars data={sets} percent={false} digits={3} highlight={['Last commit + last release']} caption="How well each one puts abandoned packages first (area under the precision-recall curve, 1 is perfect)" />

The best few are nearly equal, so their order could be luck. The simplest one is also the first, so that is the recency score:

> **Recency score = the average of two positions from 0 to 100 among the tracked packages: how recently a person committed, and how recently it was released on PyPI.**

If only one of the two is known, that one is used. If neither is, there is no score.

## Step 3: test it on packages it had never seen

A formula picked on some data will look good on that data. So we wrote down the test and what would count as a pass, published it, and only then looked up the answers for **packages that were in none of the earlier tests**. [The rules, with their date](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/rules/score-v2.md)

RESULTS_GO_HERE
