---
title: Search
hide_title: true
---

# Find a package by what it does

Describe what you need. Each result says why it is there, and what to be careful about.

```sql catalogue
select c.package, c.summary, c.keywords, s.score, s.status,
    s.release_recency_days as days, s.dependents_total as used_by,
    cast(s.is_archived as varchar) as is_archived, cast(s.is_inactive as varchar) as is_inactive,
    s.open_advisories, cast(s.possibly_stable as varchar) as possibly_stable
from faultline.catalog c
join faultline.scores s on s.package = c.package
order by c.package
```

<PackageSearch data={catalogue} />
