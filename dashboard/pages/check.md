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
),
moves as (
    select package, switched_to as moved_to, cast(publishers as integer) as moved,
        cast(recent as integer) >= 8 and cast(recent as integer) >= cast(publishers as integer) / 2 as leaving
    from faultline.switches
    where caution is null
    qualify row_number() over (partition by package order by cast(publishers as integer) desc, switched_to) = 1
)
select s.package, s.score, s.recency_score, s.status, s.release_recency_days as days,
    cast(s.is_archived as varchar) as is_archived, cast(s.is_inactive as varchar) as is_inactive,
    s.open_advisories, cast(s.possibly_stable as varchar) as possibly_stable,
    p.path, f.licence_flags, m.moved_to, m.moved, cast(m.leaving as varchar) as leaving
from faultline.scores s
left join paths p on p.package = s.package
left join flags f on f.package = s.package
left join moves m on m.package = s.package
order by s.package
```

```sql check_changes
select strftime(cast(seen_on as date), '%d %b %Y') as day, package, text
from faultline.changes where package is not null and package <> ''
    and cast(seen_on as date) >= current_date - interval 90 day
order by cast(seen_on as date) desc, package
```

```sql check_moves
select package, switched_to, cast(publishers as integer) as publishers
from faultline.switches where cast(known as varchar) <> 'true'
order by package, publishers desc
```

<ProjectCheck data={check_rows} changes={check_changes} moves={check_moves} />
