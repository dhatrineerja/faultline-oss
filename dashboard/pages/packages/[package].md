---
title: Package
hide_title: true
---

<script>
  import { ago } from '../../../components/site.js';
</script>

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
select 'Maintainer activity' as measure, 'People who merged or released in 90 days' as what, maintainer_activity as value, pct_maintainer_activity as position from ${p}
union all select 'Contributor retention', 'Share of earlier contributors still active', contributor_retention, pct_contributor_retention from ${p}
union all select 'Responsiveness', 'Median hours to a first maintainer reply', responsiveness_hours, pct_responsiveness from ${p}
union all select 'Pull request flow', 'Share merged or closed within 30 days', pr_flow, pct_pr_flow from ${p}
union all select 'Release recency', 'Days since the last PyPI release', release_recency_days, pct_release_recency from ${p}
union all select 'Maintainer concentration', 'Fewest people behind half of recent commits', bus_factor, pct_bus_factor from ${p}
```

```sql depends_on
select d.dependency as name, s.score
from faultline.dependencies d
left join faultline.scores s on s.package = d.dependency
where d.package = '${params.package}'
order by s.score nulls last, name
```

```sql weak
select w.step, w.name, cast(w.tracked as varchar) = 'true' as tracked, w.own_score,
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
    cast(dropped_by as integer) as dropped_by, cast(back as integer) as back, cast(tracked as varchar) = 'true' as tracked, score, caution
from faultline.switches where package = '${params.package}'
order by publishers desc, name
```

```sql came_from
select package as name, cast(publishers as integer) as publishers, cast(known as varchar) = 'true' as known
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

{#each p as r}
<div class="fl-glance" id="glance">
  <div class:warn={String(r.is_archived) === 'true' || String(r.is_inactive) === 'true' || Number(r.open_advisories) > 0}>
    <h3>Is anything wrong?</h3>
    {#if String(r.is_archived) === 'true' || String(r.is_inactive) === 'true' || Number(r.open_advisories) > 0}
    {#if String(r.is_archived) === 'true'}<p><b>Archived on GitHub</b></p>{/if}
    {#if String(r.is_inactive) === 'true'}<p><b>Not active on PyPI</b></p>{/if}
    {#if Number(r.open_advisories) > 0}<p><b>Unfixed security advisory</b> on its newest release</p>{/if}
    {:else}
    <p><b>Nothing we know of.</b> {r.status === 'unmapped' ? 'We could not match it to a GitHub repository, so this rests on PyPI and advisories only.' : 'Not archived, and no unfixed advisory on its newest release.'}</p>
    {/if}
  </div>
  <div class:warn={String(r.possibly_stable) !== 'true' && r.release_recency_days != null && Number(r.release_recency_days) > 730}>
    <h3>Is it still worked on?</h3>
    <p>Last commit by a person: <b>{ago(r.last_commit_days)}</b></p>
    <p>Last release: <b>{ago(r.release_recency_days)}</b></p>
    {#if String(r.possibly_stable) === 'true'}<p class="fl-note">Quiet, but widely relied on. It may simply be finished.</p>{/if}
  </div>
  <div>
    <h3>Are others leaving it?</h3>
    {#if switched.length > 0}
    <p><b>{switched[0].publishers} publishers</b> moved to <a href="#switched">{switched[0].name}</a> in five years, {switched[0].recent} of them in the last year.</p>
    {:else}
    <p><b>No clear pattern.</b> Few projects dropped it, or they did not agree on one replacement.</p>
    {/if}
  </div>
</div>

<div class="fl-jump">
  <KeepPackage name={params.package} />
  {#if r.repo}<a href={'https://github.com/' + r.repo}>GitHub</a>{/if}
  <a href={'https://pypi.org/project/' + params.package + '/'}>PyPI</a>
  <a href="/maintainers/">Is this yours?</a>
</div>
{/each}

{#if switched.length > 0 || came_from.length > 0 || similar.length > 0}
<h2>Alternatives</h2>
{/if}

{#if switched.length > 0}
<div class="fl-card fl-reveal fl-weak" id="switched">
  <div class="head">What others switched to</div>
  <p class="fl-note">In the last five years, {switched[0].dropped_by} publishers dropped {params.package} in a small, focused release. This is what they most often added in that same release:</p>
  <ul class="fl-links">
  {#each switched as s}
    <li>{#if s.tracked}<a href={'/packages/' + s.name + '/'}>{s.name}</a>{:else}<a href={'https://pypi.org/project/' + s.name + '/'}>{s.name}</a>{/if}<span>{#if s.caution}<span class="fl-tag low">{s.caution}</span> {/if}{s.publishers} publishers, {s.recent} in the last year{s.back >= 0.2 * s.publishers ? `, ${s.back} went the other way` : ''}{s.score == null ? '' : ' · score ' + Number(s.score).toFixed(1)}</span></li>
  {/each}
  </ul>
  <p class="fl-note">Counted from the release history of every package on PyPI. It shows what people did, not that the new package is a drop-in replacement or that there is anything wrong with this one. <a href="/about/#what-others-switched-to">How this is counted</a> · <a href="/switches/">All switches</a></p>
</div>
{/if}

{#if came_from.length > 0}
<div class="fl-card fl-reveal fl-weak">
  <div class="head">People switched here from</div>
  <ul class="fl-links">
  {#each came_from as s}
    <li>{#if s.known}<a href={'/packages/' + s.name + '/'}>{s.name}</a>{:else}<a href={'https://pypi.org/project/' + s.name + '/'}>{s.name}</a>{/if}<span>{s.publishers} publishers</span></li>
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

## The two scores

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
    <p class="fl-note">{r.n_components} of 6 activity and release measures available. Archived on GitHub: {r.is_archived}. Inactive, archived or quarantined on PyPI: {r.is_inactive}.</p>
    {/each}
  </div>
</div>

{#each p as r}
{#if r.recency_score != null}
<div class="fl-card fl-reveal">
  <div class="head">Recency score</div>
  <div class="fl-recency">
    <div class="n">{Number(r.recency_score).toFixed(1)}</div>
    <p>Only asks how recently the package was worked on: the last commit by a person and the last release, each ranked among the tracked packages.</p>
  </div>
  <p class="fl-note">The health score above looks at how the project is run. This one looks at time alone, so a finished package scores low. <a href="/score/">Why there are two scores</a></p>
</div>
{/if}
{/each}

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
  <p class="fl-note">Of everything this package installs, {weak[weak.length - 1].name} adds the most dependency risk. Its own score, before its dependencies are counted, is {Number(weak[weak.length - 1].own_score).toFixed(1)}. {weak.length === 1 ? 'It is a direct dependency.' : 'It is ' + weak.length + ' steps away, and risk counts for less with each step.'}</p>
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

## Health score over time

<p class="fl-note">Dependency risk was added to the score on 17 December 2026, so scores from before and after that date are not directly comparable. <a href="/about/">What changed</a></p>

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

<details class="fold">
<summary>What the health score is made of</summary>

<div class="fl-grid three fl-reveal">
{#each parts as r}
  <div class="fl-card">
    <h3>{r.measure}</h3>
    <p class="fl-note">{r.what}</p>
    <p style="font-family:var(--fl-head);font-size:28px;font-weight:600;color:var(--fl-walnut);margin-top:10px">{r.position == null ? 'No data' : Number(r.position).toFixed(0)}<span class="fl-note" style="font-weight:400"> {r.position == null ? '' : 'of 100'}</span></p>
    <div style="height:8px;border-radius:4px;background:var(--fl-line)"><div style={'height:8px;border-radius:4px;background:var(--fl-blue);width:' + (r.position == null ? 0 : Number(r.position)) + '%'}></div></div>
    <p class="fl-note" style="margin-top:8px">Raw value: {r.value == null ? 'none' : Number(r.value).toFixed(2)}</p>
  </div>
{/each}
</div>

<p class="fl-note">Maintainer concentration describes how a package is run, not any person. Small teams run good projects. The score counts it as a risk because a package leaning on one or two people is harder to hand over. <a href="/about/#known-biases">Known biases of the score</a></p>

</details>

<div class="fl-call fl-reveal">

A "dormant" status means no merge or release by a person in the last 90 days. A "low" confidence score rests on two or three measures, so treat it as a prompt to look, not a verdict. [How the score works](/about/)

</div>
