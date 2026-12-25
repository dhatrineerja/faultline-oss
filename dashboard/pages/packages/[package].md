---
title: Package
hide_title: true
---

```sql p
select * from faultline.scores where package = '${params.package}'
```

```sql meta
select * from faultline.meta
```

```sql history
select strftime(cast(as_of as date), '%d %b %Y') as day, cast(score as double) as score
from faultline.score_history
where package = '${params.package}'
order by cast(as_of as date)
```

```sql parts
select 'Last commit' as measure, 'Days since a person last committed' as what, last_commit_days as value, pct_last_commit as position from ${p}
union all select 'Last release', 'Days since the last release on PyPI', release_recency_days, pct_release_recency from ${p}
```

```sql facts
select 'Maintainer activity' as measure, 'People who merged or released in 90 days' as what, maintainer_activity as value from ${p}
union all select 'Contributor retention', 'Share of earlier contributors still active', contributor_retention from ${p}
union all select 'Responsiveness', 'Median hours to a first maintainer reply', responsiveness_hours from ${p}
union all select 'Pull request flow', 'Share merged or closed within 30 days', pr_flow from ${p}
union all select 'Maintainer concentration', 'Fewest people behind half of recent commits', bus_factor from ${p}
```

```sql depends_on
select d.dependency as name, s.score
from faultline.dependencies d
left join faultline.scores s on s.package = d.dependency
where d.package = '${params.package}'
order by s.score nulls last, name
```

```sql weak
select w.step, w.name, cast(w.tracked as varchar) = 'true' as tracked, w.score,
    max(w.step) over () as steps
from faultline.weak_links w
where w.package = '${params.package}'
order by w.step
```

```sql similar
select m.similar as name, s.score,
    s.score is not null and me.score is not null and s.score >= me.score + 10 as healthier
from faultline.similar m
join faultline.scores s on s.package = m.similar
join faultline.scores me on me.package = m.package
where m.package = '${params.package}'
order by cast(m.similarity as double) desc
```

```sql switched
select switched_to as name, cast(publishers as integer) as publishers, cast(recent as integer) as recent,
    cast(dropped_by as integer) as dropped_by, cast(tracked as varchar) = 'true' as tracked, score, caution
from faultline.switches where package = '${params.package}'
order by publishers desc, name
```

```sql came_from
select package as name, cast(publishers as integer) as publishers
from faultline.switches where switched_to = '${params.package}'
order by publishers desc, name
limit 8
```

```sql licence_flags
select dependency, dependency_license, cast(depth as integer) as depth
from faultline.licence_flags
where package = '${params.package}'
order by depth, dependency
```

```sql about_pkg
select summary, license from faultline.catalog where package = '${params.package}'
```

```sql crit
select criticality_rank, ranked_packages from faultline.criticality
where package = '${params.package}'
```

```sql changes
select strftime(cast(seen_on as date), '%d %b %Y') as day, text
from faultline.changes where package = '${params.package}'
order by cast(seen_on as date) desc, text
```

```sql used_by
select d.package as name, s.score
from faultline.dependencies d
left join faultline.scores s on s.package = d.package
where d.dependency = '${params.package}'
order by s.dependents_total desc, name
limit 12
```

# {params.package}

{#each about_pkg as a}
{#if a.summary}<p class="fl-summary">{a.summary}</p>{/if}
{/each}

<p class="fl-note">Repository: <Value data={p} column=repo />. Formula <Value data={meta} column=formula_version />. Scores as of <Value data={p} column=as_of />.</p>

<div class="fl-grid two fl-reveal">
  <div class="fl-stat">
    <div class="n" style="font-size:64px"><Value data={p} column=score fmt="0.0" /></div>
    <div class="l">Health score, 0 to 100 (higher is healthier)</div>
    <div style="margin-top:14px;height:10px;border-radius:5px;background:linear-gradient(90deg,#A8452E,#FFEFB9,#3F6E8C);position:relative">
      {#each p as r}
      <div style={'position:absolute;top:-4px;width:4px;height:18px;border-radius:2px;background:#3A2A1B;left:' + Math.min(Math.max(Number(r.score), 0), 100) + '%'}></div>
      {/each}
    </div>
  </div>
  <div class="fl-card">
    <div class="head">About this score</div>
    {#each p as r}
    <p><span class={'fl-tag ' + (r.status === 'dormant' ? 'dormant' : r.status === 'scored' ? '' : 'muted')}>{r.status}</span>
    <span class={'fl-tag ' + (r.confidence === 'low' ? 'low' : '')}>{r.confidence} confidence</span>
    {#if String(r.possibly_stable) === 'true'}<span class="fl-tag stable">possibly stable</span>{/if}</p>
    {#if String(r.possibly_stable) === 'true'}
    <p class="fl-note"><b>A low score may not be bad news here.</b> The score measures recent maintenance activity. This package is quiet, but {r.dependents_total} tracked packages rely on it, it is not archived and we know of no unfixed security advisory. It may simply be finished.</p>
    {/if}
    <p class="fl-note">{r.confidence === 'low' ? 'Only one of the two parts of the score is known. ' : ''}Archived on GitHub: {r.is_archived}. Inactive, archived or quarantined on PyPI: {r.is_inactive}.</p>
    {/each}
  </div>
</div>

<div class="fl-card fl-reveal" id="changes">
  <div class="head">Follow this package</div>
  <p class="fl-note">Get told when it is archived, marked inactive, gets an unfixed security advisory, or releases again after a long silence. Add <a href={'/feeds/' + params.package + '.xml'} data-sveltekit-reload>this feed</a> to any feed reader, or to Slack with its RSS app. No account needed.</p>
  {#if changes.length > 0}
  <ul class="fl-links">
  {#each changes as c}
    <li><span>It {c.text}</span><span>{c.day}</span></li>
  {/each}
  </ul>
  {/if}
</div>

## Score over time

<p class="fl-note">The formula changed to version 2, so the line starts again from there. <a href="/score/">What changed and why</a></p>

{#if history.length > 1}
<div class="fl-card fl-reveal">
<LineChart data={history} x=day sort=false y=score yMin=0 yMax=100 yAxisTitle="Score" markers=true />
</div>
{:else}
<div class="fl-card fl-reveal fl-trend">
  <svg viewBox="0 0 140 56" aria-hidden="true"><path d="M4 44 L36 38 L68 41 L100 26 L136 18" fill="none" stroke="#BCD1DE" stroke-width="4" stroke-linecap="round" stroke-dasharray="1 9"/><circle cx="136" cy="18" r="6" fill="#3F6E8C"/></svg>
  <div><h3>History starts here</h3><p class="fl-note">Scores are saved at each build from now on, so a trend line appears once there are two or more dates.</p></div>
</div>
{/if}

## What the score is made of

The score is the average of these two positions among the tracked packages. 100 is the most recent, 0 the longest ago. [Why only these two](/score/)

<div class="fl-grid two fl-reveal">
{#each parts as r}
  <div class="fl-card">
    <h3>{r.measure}</h3>
    <p class="fl-note">{r.what}: {r.value == null ? 'not known' : Number(r.value).toFixed(0)}</p>
    <p style="font-family:var(--fl-head);font-size:28px;font-weight:600;color:var(--fl-walnut);margin-top:10px">{r.position == null ? 'No data' : Number(r.position).toFixed(0)}<span class="fl-note" style="font-weight:400"> {r.position == null ? '' : 'of 100'}</span></p>
    <div style="height:8px;border-radius:4px;background:var(--fl-line)"><div style={'height:8px;border-radius:4px;background:var(--fl-blue);width:' + (r.position == null ? 0 : Number(r.position)) + '%'}></div></div>
  </div>
{/each}
</div>

## Also worth knowing

These describe how the project is run. They are not part of the score, because in our tests they did not help to tell which packages go quiet.

<div class="fl-grid three fl-reveal">
{#each facts as r}
  <div class="fl-card">
    <h3>{r.measure}</h3>
    <p class="fl-note">{r.what}</p>
    <p style="font-family:var(--fl-head);font-size:24px;font-weight:600;color:var(--fl-walnut);margin-top:10px">{r.value == null ? 'Too little data' : Number.isInteger(Number(r.value)) ? Number(r.value) : Number(r.value).toFixed(2)}</p>
  </div>
{/each}
</div>

<p class="fl-note">Maintainer concentration describes how a package is run, not any person. Small teams run good projects.</p>

## What it is connected to

<div class="fl-grid two fl-reveal">
  <div class="fl-card">
    <div class="head">Depends on</div>
    {#each p as r}
    {#if Number(r.dependencies_total) > 0}
    <p class="fl-note">{r.dependencies_total} {Number(r.dependencies_total) === 1 ? 'package' : 'packages'} in its dependency tree. Direct dependencies that we track, weakest first:</p>
    {:else if r.graph_terms_included === true || r.graph_terms_included === 'true'}
    <p class="fl-note">No dependencies.</p>
    {:else}
    <p class="fl-note">No dependency data for this package.</p>
    {/if}
    {/each}
    <ul class="fl-links">
    {#each depends_on as d}
      <li><a href={'/packages/' + d.name + '/'}>{d.name}</a><span>{d.score == null ? 'no score' : Number(d.score).toFixed(1)}</span></li>
    {/each}
    </ul>
  </div>
  <div class="fl-card">
    <div class="head">Used by</div>
    {#each p as r}
    {#each crit as k}
    <p><b>Criticality: #{k.criticality_rank}</b> <span class="fl-note">of {k.ranked_packages} packages that others depend on. Ranked with PageRank, so being used by widely used packages counts for more. Not part of the health score.</span></p>
    {/each}
    {#if Number(r.dependents_total) > 0}
    <p class="fl-note">{r.dependents_total} tracked {Number(r.dependents_total) === 1 ? 'package has' : 'packages have'} it in their dependency tree, {r.dependents_direct} directly. Most widely used of the direct ones:</p>
    {:else}
    <p class="fl-note">No tracked package depends on it.</p>
    {/if}
    {/each}
    <ul class="fl-links">
    {#each used_by as d}
      <li><a href={'/packages/' + d.name + '/'}>{d.name}</a><span>{d.score == null ? 'no score' : Number(d.score).toFixed(1)}</span></li>
    {/each}
    </ul>
  </div>
</div>

{#if weak.length > 0}
<div class="fl-card fl-reveal fl-weak">
  <div class="head">Weakest link</div>
  <p class="fl-path">
    <b>{params.package}</b>
    {#each weak as w}
      <span aria-hidden="true">→</span>
      {#if w.tracked}<a href={'/packages/' + w.name + '/'}>{w.name}</a>{:else}<span>{w.name}</span>{/if}
    {/each}
  </p>
  <p class="fl-note">Of everything this package installs, {weak[weak.length - 1].name} is the weakest. Its score is {Number(weak[weak.length - 1].score).toFixed(1)}. {weak.length === 1 ? 'It is a direct dependency.' : 'It is ' + weak.length + ' steps away, and a package counts for less with each step.'} This is not part of the score.</p>
</div>
{/if}

{#if switched.length > 0}
<div class="fl-card fl-reveal fl-weak" id="switched">
  <div class="head">What others switched to</div>
  <p class="fl-note">In the last five years, {switched[0].dropped_by} publishers dropped {params.package} in a small, focused release. This is what they most often added in that same release:</p>
  <ul class="fl-links">
  {#each switched as s}
    <li>{#if s.tracked}<a href={'/packages/' + s.name + '/'}>{s.name}</a>{:else}<a href={'https://pypi.org/project/' + s.name + '/'}>{s.name}</a>{/if}<span>{#if s.caution}<span class="fl-tag low">{s.caution}</span> {/if}{s.publishers} publishers, {s.recent} in the last year{s.score == null ? '' : ' · score ' + Number(s.score).toFixed(1)}</span></li>
  {/each}
  </ul>
  <p class="fl-note">Counted from the release history of every package on PyPI. It shows what people did, not that the new package is a drop-in replacement or that there is anything wrong with this one. <a href="/about/#what-others-switched-to">How this is counted</a></p>
</div>
{/if}

{#if came_from.length > 0}
<div class="fl-card fl-reveal fl-weak">
  <div class="head">People switched here from</div>
  <ul class="fl-links">
  {#each came_from as s}
    <li><a href={'/packages/' + s.name + '/'}>{s.name}</a><span>{s.publishers} publishers</span></li>
  {/each}
  </ul>
</div>
{/if}

{#if similar.length > 0}
<div class="fl-card fl-reveal fl-weak">
  <div class="head">Similar packages</div>
  <p class="fl-note">Found by comparing what packages say they do on PyPI. They may not be drop-in replacements.</p>
  <ul class="fl-links">
  {#each similar as s}
    <li><a href={'/packages/' + s.name + '/'}>{s.name}</a><span>{#if s.healthier}<span class="fl-tag">scores higher</span> {/if}{s.score == null ? 'no score' : Number(s.score).toFixed(1)}</span></li>
  {/each}
  </ul>
</div>
{/if}

{#if licence_flags.length > 0}
<div class="fl-card fl-reveal fl-weak">
  <div class="head">Licences worth checking</div>
  <p class="fl-note">This package is offered under a permissive licence, and its dependency tree includes {licence_flags.length === 1 ? 'a package' : 'packages'} under the GPL or AGPL. That can matter if you distribute what you build. This is read automatically from PyPI metadata and is not legal advice.</p>
  <ul class="fl-links">
  {#each licence_flags as f}
    <li><a href={'/packages/' + f.dependency + '/'}>{f.dependency}</a><span>{f.dependency_license}</span></li>
  {/each}
  </ul>
</div>
{/if}

<div class="fl-call fl-reveal">

A "dormant" status means no merge or release by a person in the last 90 days. A "low" confidence score rests on one date instead of two, so treat it as a prompt to look, not a verdict. [How the score works](/about/)

</div>
