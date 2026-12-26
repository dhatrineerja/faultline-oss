---
title: Faultline
hide_title: true
---

<script>
  import { goto } from '$app/navigation';
  let typed = '';
  function go() {
    const names = typed.split(/[\s,]+/).filter(Boolean);
    if (names.length) goto('/check/#packages=' + encodeURIComponent(names.join(','))) /* after the #, so it is never sent to a server */;
  }
</script>

```sql meta
select * from faultline.meta
```

```sql moving
select package, switched_to, cast(recent as integer) as recent
from faultline.switches
where cast(recent as integer) >= 8 and cast(recent as integer) >= cast(publishers as integer) / 2
order by recent desc, package
limit 5
```

```sql switch_count
select count(distinct package) as packages from faultline.switches
```

```sql hidden
select avg(case when depth > 1 then 1.0 else 0 end) as share
from (select package, max(cast(step as integer)) as depth from faultline.weak_links group by 1)
```

<section class="fl-landing-hero">
  <div class="fl-reveal">
    <p class="num" style="font-family:var(--fl-head);font-weight:500;letter-spacing:.09em;text-transform:uppercase;font-size:14px;color:var(--fl-muted)">Check your Python packages</p>
    <h1>See which packages have gone quiet, and what others switched to.</h1>
    <p>Type the packages you use. Faultline shows which ones are archived, quiet or resting on something fragile, and where other projects went instead.</p>
    <form class="fl-search" on:submit|preventDefault={go}>
      <input bind:value={typed} placeholder="requests, pygame, toml" aria-label="The packages you use" />
      <button type="submit">Check</button>
    </form>
    <div class="fl-btns">
      <a class="fl-btn" href="/check/">Paste a requirements file</a>
      <a class="fl-btn alt" href="/switches/">What people switched to</a>
      <a class="fl-btn alt" href="/teams/">For teams</a>
    </div>
    <p class="fl-note">Free, no account. Your list stays in your browser.</p>
  </div>
  <div class="fl-art fl-reveal d2"><img src="/img/hero.svg" alt="A chain of packages where the last one has a crack" /></div>
</section>

<section class="fl-chapter flip fl-reveal">
  <div>
    <div class="num">Chapter 1 · The way out</div>
    <h2>Leaving a package? See where others went.</h2>
    <p>Many tools stop at "this package looks risky". Faultline reads five years of releases across all of PyPI and counts what projects added when they dropped something. Today it has an answer for <b><Value data={switch_count} column=packages /></b> packages.</p>
    <p><a href="/switches/">See all the switches</a></p>
  </div>
  <div class="fl-art">
    <div class="fl-card"><div class="head">Moving right now</div>
      <ul class="fl-links">
      {#each moving as m}
        <li><a href={'/switches/?from=' + m.package}>{m.package} → {m.switched_to}</a><span>{m.recent} publishers in a year</span></li>
      {/each}
      </ul>
    </div>
  </div>
</section>

<section class="fl-chapter fl-reveal">
  <div>
    <div class="num">Chapter 2 · The problem</div>
    <h2>Stars measure popularity, not health.</h2>
    <p>left-pad, Log4Shell, the xz backdoor. Each one was a story about <b>who maintains a package</b> and what it quietly depends on, not about how many people liked it.</p>
    <p>A package can look perfect on its own page and still lean on a project nobody has touched in a year.</p>
  </div>
  <div class="fl-art"><div class="fl-stat" style="padding:40px"><div class="fl-big"><Value data={hidden} column=share fmt="0%" /></div><div class="l">of the time, a package's weakest link is a dependency of a dependency: something you never chose</div></div></div>
</section>

<section class="fl-chapter flip fl-reveal">
  <div>
    <div class="num">Chapter 3 · The signal</div>
    <h2>Transparent scores, built from activity.</h2>
    <p>Seven measures turn public GitHub, PyPI and deps.dev data into a single 0 to 100 score: who is still merging, whether contributors stay, how fast people reply, how often releases ship, what it depends on.</p>
    <p>A second score looks only at how recently a package was worked on. <a href="/score/">Why there are two</a></p>
    <p>Both formulas are written down, versioned and open. Anyone can recompute them.</p>
  </div>
  <div class="fl-art">
    <div class="fl-steps">
      <div class="fl-card"><img src="/img/icon-track.svg" alt="" /><h3>Track</h3><p class="fl-note">Activity from public data</p></div>
      <div class="fl-card"><img src="/img/icon-map.svg" alt="" /><h3>Map</h3><p class="fl-note">Where risk hides</p></div>
      <div class="fl-card"><img src="/img/icon-prove.svg" alt="" /><h3>Prove</h3><p class="fl-note">Test it against history</p></div>
    </div>
  </div>
</section>

<section class="fl-chapter fl-reveal">
  <div>
    <div class="num">Chapter 4 · The picture today</div>
    <h2>Most packages are fine. Some need support.</h2>
    <p><b><Value data={meta} column=scored /></b> packages are scored and <b><Value data={meta} column=dormant /></b> are dormant: no merge or release by a person in 90 days. Dormant is a prompt to look, because a finished, stable package can look quiet too.</p>
    <p class="fl-note">Scores as of <Value data={meta} column=as_of />. Wording is always about packages, never about people.</p>
  </div>
  <div class="fl-art">
    <div class="fl-grid two" style="margin:0">
      <div class="fl-stat"><div class="n"><Value data={meta} column=scored /></div><div class="l">Scored</div></div>
      <div class="fl-stat" style="background:var(--fl-butter)"><div class="n"><Value data={meta} column=dormant /></div><div class="l">Dormant</div></div>
    </div>
  </div>
</section>

<section class="fl-chapter flip fl-reveal">
  <div>
    <div class="num">Chapter 5 · The test</div>
    <h2>We test our own scores, and publish where they fail.</h2>
    <p>The rules are written down before the results are known. On past data the health score beat a random list but lost to simply checking the last commit, and we say so. From January 2027 the rankings are saved in public every quarter and graded a year later.</p>
    <p><a href="/score/">What the tests showed</a> · <a href="/record/">The forecast record</a></p>
  </div>
  <div class="fl-art">
    <div class="fl-card"><div class="head">Always shown with a score</div><p>Score, status, confidence, formula version and date.</p><p class="fl-note">Low confidence means only two or three measures were available.</p></div>
  </div>
</section>

<section class="fl-end fl-reveal">

## Now check the packages you rely on.

Free to use and share with credit, under CC BY 4.0.

<div class="fl-btns">
  <a class="fl-btn" href="/check/">Check my project</a>
  <a class="fl-btn alt" href="/search/">Search packages</a>
  <a class="fl-btn alt" href="/about/">How the score works</a>
  <a class="fl-btn alt" href="/overview/">Overview</a>
</div>

</section>
