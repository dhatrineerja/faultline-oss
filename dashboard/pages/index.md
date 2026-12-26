---
title: Faultline
hide_title: true
---

<script>
  import { goto } from '$app/navigation';
  import { starts } from '../components/site.js';
  let typed = '';
  function go() {
    const names = typed.split(/[\s,]+/).filter(Boolean);
    if (names.length) goto('/check/#packages=' + encodeURIComponent(names.join(','))) /* after the #, so it is never sent to a server */;
  }
</script>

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

<section class="fl-landing-hero">
  <div class="fl-reveal">
    <p class="num" style="font-family:var(--fl-head);font-weight:500;letter-spacing:.09em;text-transform:uppercase;font-size:14px;color:var(--fl-muted)">Check your Python packages</p>
    <h1>See which packages have gone quiet, and what others switched to.</h1>
    <p>Type the packages you use. Faultline shows which ones are archived, quiet or resting on something fragile, and where other projects went instead.</p>
    <form class="fl-search" on:submit|preventDefault={go}>
      <input bind:value={typed} placeholder="requests, pygame, toml" aria-label="The packages you use" />
      <button type="submit">Check</button>
    </form>
    <p class="fl-note">Free, no account. Your list stays in your browser. Or <a href="/check/">paste a requirements file</a>.</p>
  </div>
  <div class="fl-art fl-reveal d2"><img src="/img/hero.svg" alt="A chain of packages where the last one has a crack" /></div>
</section>

<section class="fl-reveal">
<h2>What brings you here?</h2>
<div class="fl-starts">
{#each starts as s}
  <a href={s.href}><b>{s.who}</b><span>{s.what}</span></a>
{/each}
</div>
</section>

<section class="fl-chapter flip fl-reveal">
  <div>
    <div class="num">The way out</div>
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
    <div class="num">The test</div>
    <h2>We test our own scores, and publish where they fail.</h2>
    <p>The rules are written down before the results are known. On past data the health score beat a random list but lost to simply checking the last commit, and we say so. From January 2027 the rankings are saved in public every quarter and graded a year later.</p>
    <p><a href="/score/">What the tests showed</a> · <a href="/record/">The forecast record</a></p>
  </div>
  <div class="fl-art">
    <div class="fl-card"><div class="head">Always shown with a score</div><p>Score, status, confidence, formula version and date.</p><p class="fl-note">Low confidence means only two or three measures were available.</p></div>
  </div>
</section>
