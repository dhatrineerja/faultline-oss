---
title: Status
hide_title: true
---

# Status

How fresh the data is. The site is rebuilt after each good data refresh. If a run fails, the last good data stays up.

```sql meta
select * from faultline.meta
```

<div class="fl-grid fl-reveal">
  <div class="fl-stat"><div class="n" style="font-size:26px;padding:10px 0"><Value data={meta} column=built_at /></div><div class="l">Site built</div></div>
  <div class="fl-stat"><div class="n" style="font-size:26px;padding:10px 0"><Value data={meta} column=as_of /></div><div class="l">Scores as of</div></div>
  <div class="fl-stat"><div class="n"><Value data={meta} column=repos_waiting /></div><div class="l">Repos waiting for a read</div></div>
  <div class="fl-stat"><div class="n"><Value data={meta} column=formula_version /></div><div class="l">Formula version</div></div>
</div>

<div class="fl-call fl-reveal">

The refresh starts about every 30 minutes, and now and then one is skipped. Pipeline claims (gaps, lag, headroom) are checked daily and published in the project repository under `docs/evidence`.

</div>
