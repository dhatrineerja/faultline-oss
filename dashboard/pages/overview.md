---
title: Overview
hide_title: true
---

```sql meta
select * from faultline.meta
```

```sql watch
select package, score, status, confidence, release_recency_days as days
from faultline.scores
where score is not null
order by score asc
limit 5
```

```sql dist
select
  cast(floor(score / 10) * 10 as integer) as band_start,
  printf('%d to %d', cast(floor(score / 10) * 10 as integer), cast(floor(score / 10) * 10 as integer) + 10) as band,
  count(*) as packages
from faultline.scores
where score is not null
group by 1, 2
order by 1
```

# Overview

The whole tracked set at a glance. Packages with **low recent activity** or that may **need support** are listed on their own page. A score supports a decision. It does not replace a security review.

<div class="fl-grid fl-reveal">
  <div class="fl-stat"><div class="n"><Value data={meta} column=packages /></div><div class="l">Packages tracked</div></div>
  <div class="fl-stat"><div class="n"><Value data={meta} column=scored /></div><div class="l">Scored</div></div>
  <div class="fl-stat"><div class="n"><Value data={meta} column=dormant /></div><div class="l">Dormant</div></div>
  <div class="fl-stat"><div class="n" style="font-size:30px;padding:8px 0"><Value data={meta} column=as_of /></div><div class="l">Scores as of</div></div>
</div>

## Lowest scores right now

<div class="fl-grid fl-reveal" style="grid-template-columns:repeat(5,1fr)">
{#each watch as r}
  <div class="fl-card">
    <h3><a href={'/packages/' + r.package + '/'}>{r.package}</a></h3>
    <div class="fl-stat" style="padding:10px 14px;margin:8px 0"><div class="n" style="font-size:30px">{Number(r.score).toFixed(1)}</div></div>
    <p class="fl-note">{r.status}, {r.confidence} confidence</p>
  </div>
{/each}
</div>

[See the full list that needs support](/needs-support/)

## How scores are spread

<div class="fl-reveal">

<BarChart data={dist} x=band y=packages sort=false yAxisTitle="Packages" xAxisTitle="Score band" />

</div>

<div class="fl-call">

Scores cover the 90 days up to the end of the "as of" day. Higher means healthier. [How the score works](/about/)

</div>
