---
title: Data
hide_title: true
---

# Data and licence

```sql meta
select * from faultline.meta
```

<div class="fl-grid two fl-reveal">
  <div class="fl-card">
    <div class="head">Download</div>
    <p>Package-level scores, component values and the formula version, as CSV and Parquet, on Hugging Face.</p>
    <p><a href="https://huggingface.co/datasets/dhatrineerja/faultline-scores">Faultline scores dataset</a></p>
    <p class="fl-note">Scores as of <Value data={meta} column=as_of />, formula <Value data={meta} column=formula_version />.</p>
  </div>
  <div class="fl-card">
    <div class="head">Licence and credit</div>
    <p>Free to use, share and adapt, including commercially, with credit under <b>CC BY 4.0</b>.</p>
    <p><b>Package scores by Faultline (Dhatri Neerja), CC BY 4.0.</b></p>
  </div>
</div>

## Upstream sources

Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the PyPI and GitHub Advisory sources). The download counts that pick the tracked packages come from the hugovk top-pypi-packages list.

## What is not published

Only package-level results are published. The raw event data holds GitHub usernames and stays private.

## Columns

| Column | Meaning |
| --- | --- |
| package, repo | PyPI name and matched GitHub repository |
| score | 0 to 100, higher is healthier |
| status, confidence | scored, dormant, unmapped; normal or low |
| last_commit_days, release_recency_days | The two measures behind the score |
| maintainer_activity ... bus_factor | Facts about how the project is run, not in the score |
| pct_* | Each measure's 0 to 100 position among the tracked packages |
| score_v1 | The previous version of the score, kept for comparison |
| dependency_risk | 0 to 100, higher is riskier. Part of version 1 only |
| open_advisories | Unfixed security advisories affecting the newest release |
| dependencies_total | Packages in its dependency tree |
| dependents_total, dependents_direct | Tracked packages that depend on it, anywhere in their tree and directly |
| possibly_stable | true for a package that is quiet but widely relied on, not archived and with no unfixed advisory. A label for reading the score, not part of it |
| as_of, formula_version | The day the scores cover and the formula used |
