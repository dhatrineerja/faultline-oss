---
title: What people switched to
hide_title: true
---

# Moving off a package? See where others went.

When a project drops one dependency and adds another in the same small release, that is a sign of a switch. Faultline looks for this in the last five years of releases of **every package on PyPI**.

```sql moves
select package, switched_to, publishers, recent, dropped_by, back, cast(known as varchar) as known,
    cast(tracked as varchar) as tracked, score, caution
from faultline.switches
order by package
```

<SwitchFinder data={moves} />

## How to read this

- **A publisher is one author or company.** One with 200 packages counts once.
- **It shows what people did.** It does not mean the new package is a drop-in replacement, or that anything is wrong with the old one.
- **It can be wrong.** Of 18 well-known switches on a list written before the first run, 16 were found. Of 4 packages that should have had no suggestion, 1 got one. [The check](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/evidence/switch-check.md) and [how this is counted](/about/#what-others-switched-to)
- **Some names on the left are only stand-ins.** `sklearn` and `bs4`, for example, stood in for `scikit-learn` and `beautifulsoup4`.
- **"Not checked by Faultline"** means the package is outside the 2,000 we track. Look at it before you install it.
