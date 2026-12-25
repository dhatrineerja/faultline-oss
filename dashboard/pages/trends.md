---
title: Trends
hide_title: true
---

# Trends

What is moving across the 2,000 tracked packages. Nothing on this page changes any health score.

```sql rising
select package, '/packages/' || package || '/' as link, cast(growth as double) as growth,
    cast(last_90_days as double) as last_90_days, cast(score as double) as score
from faultline.rising
order by growth desc
```

```sql switches
select package, '/packages/' || package || '/#switched' as link, switched_to,
    cast(recent as integer) as recent, cast(publishers as integer) as publishers, caution
from faultline.switches
where cast(recent as integer) >= 5
order by recent desc, package
```

```sql returned
select package, '/packages/' || package || '/' as link, version,
    strftime(cast(released_on as date), '%d %b %Y') as released,
    round(cast(silent_days as double) / 365, 1) as years_silent
from faultline.returned
order by cast(released_on as date) desc
```

```sql cohorts
select cohort, cast(packages as integer) as packages, cast(median_score as double) as median_score,
    cast(dormant_share as double) as dormant_share
from faultline.cohorts
order by cohort = 'Before 2014' desc, cohort
```

```sql funnel
select stage, cast(pull_requests as integer) as pull_requests,
    cast(pull_requests as double) / max(cast(pull_requests as double)) over () as share
from faultline.pr_funnel
order by cast(step as integer)
```

## Rising

Packages whose downloads grew by half or more: the last 90 days compared with the 90 days before. Only packages that already had 100,000 downloads in the earlier period.

<DataTable data={rising} link=link rows=10>
  <Column id=package />
  <Column id=growth title="Growth" fmt='0.0"×"' />
  <Column id=last_90_days title="Downloads, last 90 days" fmt='#,##0' />
  <Column id=score title="Health score" fmt="0.0" />
</DataTable>

## What people are switching to

When a package drops one dependency and adds another in the same small release, that is a sign of a switch. Counted across every package on PyPI, by how many different publishers did it in the last 12 months. [How this is counted](/about/#what-others-switched-to)

<DataTable data={switches} link=link rows=15>
  <Column id=package title="Dropped" />
  <Column id=switched_to title="Added" />
  <Column id=recent title="Publishers, last 12 months" />
  <Column id=publishers title="Last 5 years" />
  <Column id=caution title="Careful" />
</DataTable>

## Released again after years

Packages with a release in the last six months that came after two years or more with none. Often this is good news. It is also worth reading the changes before you upgrade, because a long-idle package changing hands is one way bad releases happen. This is a prompt to look and says nothing about any particular release.

<DataTable data={returned} link=link rows=10>
  <Column id=package />
  <Column id=version />
  <Column id=released title="Released" />
  <Column id=years_silent title="Years without a release before it" fmt="0.0" />
</DataTable>

## By launch year

Today's popular packages, grouped by the year they first appeared on PyPI. These are only the packages that are still in the top 2,000, so older groups are the survivors of their year.

<DataTable data={cohorts} rows=all>
  <Column id=cohort title="First release" />
  <Column id=packages />
  <Column id=median_score title="Median health score" fmt="0.0" />
  <Column id=dormant_share title="Dormant now" fmt="0%" />
</DataTable>

## What happens to a pull request

Every pull request that people opened on these projects in a 90-day window ending 90 days ago, so each one has had the same time to be decided. Bots and drafts are left out.

<div class="fl-card fl-funnel">
{#each funnel as f}
  <div class="row">
    <div class="label"><span>{f.stage}</span><b>{Number(f.pull_requests).toLocaleString('en-US')} <span class="fl-note">({Math.round(Number(f.share) * 100)}%)</span></b></div>
    <div class="track"><div style={'width:' + (Number(f.share) * 100) + '%'}></div></div>
  </div>
{/each}
</div>

## What changed lately

```sql changed
select strftime(cast(seen_on as date), '%d %b %Y') as day, package, text as change, '/packages/' || package || '/' as link
from faultline.changes where package is not null and package <> ''
order by cast(seen_on as date) desc, package
limit 100
```

Packages that were archived, marked inactive, got an unfixed security advisory or had one fixed, or released again after a year or more. Recorded since 26 December 2026. Follow all of them with <a href="/all-changes.xml" data-sveltekit-reload>one feed</a>, or a single package from its own page.

{#if changed.length > 0}
<DataTable data={changed} rows=15 link=link>
  <Column id=day title="Seen on" />
  <Column id=package title="Package" />
  <Column id=change title="Change" />
</DataTable>
{:else}
<p class="fl-note">Nothing yet.</p>
{/if}
