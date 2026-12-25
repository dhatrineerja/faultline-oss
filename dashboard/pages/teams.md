---
title: For teams
hide_title: true
---

# Faultline for teams

Tell us which repos your company runs and get one report for all of them: what to fix first, how it is connected, and which package hits the most teams. It reads dependency files and SBOMs, and gives you a dated record of what was checked. No signup.

```sql team_rows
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
alternatives as (
    select m.package, m.similar as alt, o.score as alt_score
    from faultline.similar m
    join faultline.scores o on o.package = m.similar
    join faultline.scores me on me.package = m.package
    where o.score >= me.score + 10
        and cast(o.is_archived as varchar) <> 'true' and cast(o.is_inactive as varchar) <> 'true'
    qualify row_number() over (partition by m.package order by cast(m.similarity as double) desc) = 1
),
moves as (
    select package, switched_to as moved_to, cast(publishers as integer) as moved
    from faultline.switches
    where caution is null
    qualify row_number() over (partition by package order by cast(publishers as integer) desc, switched_to) = 1
)
select s.package, s.score, s.recency_score, s.status, s.release_recency_days as days,
    cast(s.is_archived as varchar) as is_archived, cast(s.is_inactive as varchar) as is_inactive,
    s.open_advisories, cast(s.possibly_stable as varchar) as possibly_stable,
    p.path, f.licence_flags, a.alt, a.alt_score, m.moved_to, m.moved,
    r.growth, strftime(cast(b.released_on as date), '%d %b %Y') as returned_on
from faultline.scores s
left join paths p on p.package = s.package
left join flags f on f.package = s.package
left join alternatives a on a.package = s.package
left join moves m on m.package = s.package
left join faultline.rising r on r.package = s.package
left join faultline.returned b on b.package = s.package
order by s.package
```

```sql data_date
select strftime(cast(as_of as date), '%Y-%m-%d') as as_of, formula_version from faultline.meta
```

<TeamReport data={team_rows} meta={data_date} />

## Keep watching

Add the [Faultline GitHub Action](https://github.com/dhatrineerja/faultline-oss/blob/main/docs/action.md) to get a comment on pull requests that add a package worth a look, or a weekly issue with the full list, optionally in Slack or Discord. It only reports unless you tell it to fail. A flag is a reason to look, not proof something is wrong.
