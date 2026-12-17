{{ config(materialized='table') }}
-- What happens to a pull request from a person: all those opened in a 90-day window that ended
-- 90 days ago, so every one of them has had 90 days to be decided. Counts only, no names.
with now_ as (
    select max(as_of) as as_of from {{ ref('health_score') }}
),

prs as (
    select p.*
    from {{ ref('stg_gh_prs') }} as p, now_
    where cast(p.created_at as date) > now_.as_of - 180
        and cast(p.created_at as date) <= now_.as_of - 90
        and not coalesce(p.is_draft, false)
        and p.author is not null
        and lower(p.author) not in (select lower(name) from {{ ref('bots') }})
        and not regexp_matches(lower(p.author), '(\[bot\]|-bot)$')
)

select 1 as step, 'Opened' as stage, count(*) as pull_requests from prs
union all
select 2, 'Merged or closed within 90 days', count(*) from prs
where coalesce(merged_at, closed_at) < created_at + interval 90 day
union all
select 3, 'Merged within 90 days', count(*) from prs where merged_at < created_at + interval 90 day
union all
select 4, 'Merged within 7 days', count(*) from prs where merged_at < created_at + interval 7 day
