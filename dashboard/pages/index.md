---
title: Faultline
hide_title: true
---

<script>
  import { goto } from '$app/navigation';
  let typed = '';
  function go(names) {
    const hit = names.find((n) => n.package === typed.trim());
    if (hit) goto('/packages/' + hit.package + '/');
  }
</script>

```sql meta
select * from faultline.meta
```

```sql names
select package from faultline.scores order by package
```

```sql hidden
select avg(case when depth > 1 then 1.0 else 0 end) as share
from (select package, max(cast(step as integer)) as depth from faultline.weak_links group by 1)
```

<section class="fl-landing-hero">
  <div class="fl-reveal">
    <p class="num" style="font-family:var(--fl-head);font-weight:500;letter-spacing:.09em;text-transform:uppercase;font-size:14px;color:var(--fl-muted)">Open-source package health</p>
    <h1>Find the weak link before something breaks.</h1>
    <p>Faultline watches <b><Value data={meta} column=packages /></b> widely used Python packages and shows which ones are quiet, stretched thin or resting on something fragile.</p>
    <form class="fl-search" on:submit|preventDefault={() => go(names)}>
      <input list="fl-pkgs" bind:value={typed} on:change={() => go(names)} placeholder="Search a package" aria-label="Search a package" />
      <datalist id="fl-pkgs">{#each names as n}<option value={n.package}></option>{/each}</datalist>
      <button type="submit">Look up</button>
    </form>
    <div class="fl-btns">
      <a class="fl-btn" href="/check/">Check my project</a>
      <a class="fl-btn alt" href="/search/">Find a package for a job</a>
      <a class="fl-btn alt" href="/trends/">See what's trending</a>
    </div>
  </div>
  <div class="fl-art fl-reveal d2"><img src="/img/hero.svg" alt="A chain of packages where the last one has a crack" /></div>
</section>

<section class="fl-chapter fl-reveal">
  <div>
    <div class="num">Chapter 1 · The problem</div>
    <h2>Stars measure popularity, not health.</h2>
    <p>left-pad, Log4Shell, the xz backdoor. Each one was a story about <b>who maintains a package</b> and what it quietly depends on, not about how many people liked it.</p>
    <p>A package can look perfect on its own page and still lean on a project nobody has touched in a year.</p>
  </div>
  <div class="fl-art"><div class="fl-stat" style="padding:40px"><div class="fl-big"><Value data={hidden} column=share fmt="0%" /></div><div class="l">of the time, a package's weakest link is a dependency of a dependency: something you never chose</div></div></div>
</section>

<section class="fl-chapter flip fl-reveal">
  <div>
    <div class="num">Chapter 2 · The signal</div>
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
    <div class="num">Chapter 3 · The picture today</div>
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
    <div class="num">Chapter 4 · The honesty</div>
    <h2>It tells you how sure it is, and how fresh.</h2>
    <p>Every score carries a confidence label and the date it covers. The site rebuilds after each good data refresh, and if a run fails the last good data stays up.</p>
  </div>
  <div class="fl-art">
    <div class="fl-card"><div class="head">Always shown with a score</div><p>Score, status, confidence, formula version and date.</p><p class="fl-note">Low confidence means only two or three measures were available.</p></div>
  </div>
</section>

<section class="fl-end fl-reveal">

## Now look up the packages you rely on.

Free to use and share with credit, under CC BY 4.0.

<div class="fl-btns">
  <a class="fl-btn" href="/check/">Check my project</a>
  <a class="fl-btn alt" href="/search/">Search packages</a>
  <a class="fl-btn alt" href="/about/">How the score works</a>
  <a class="fl-btn alt" href="/overview/">Overview</a>
</div>

</section>
