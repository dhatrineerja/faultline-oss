---
title: Check my project
hide_title: true
---

# Check my project

Paste your `requirements.txt` to see which of your dependencies might need attention, and where the weakest link in each one is. Versions are ignored: this is about how each project is doing now.

```sql check_rows
with paths as (
    select package, string_agg(name, ' → ' order by cast(step as integer)) as path
    from faultline.weak_links
    group by package
),
flags as (
    select package, string_agg(dependency, ', ') as licence_flags
    from faultline.licence_flags
    group by package
)
select s.package, s.score, s.status, s.release_recency_days as days,
    cast(s.is_archived as varchar) as is_archived, cast(s.is_inactive as varchar) as is_inactive,
    s.open_advisories, cast(s.possibly_stable as varchar) as possibly_stable,
    p.path, f.licence_flags
from faultline.scores s
left join paths p on p.package = s.package
left join flags f on f.package = s.package
order by s.package
```

<ProjectCheck data={check_rows} />
