{{ config(materialized='table') }}
-- Tracked packages grouped by the year of their first PyPI release, with how each group is doing.
select
    case when year(cast(p.first_release_at as timestamp)) < 2014 then 'Before 2014'
        else cast(year(cast(p.first_release_at as timestamp)) as varchar) end as cohort,
    count(*) as packages,
    round(median(h.score), 1) as median_score,
    round(avg(case when h.status = 'dormant' then 1.0 else 0 end), 3) as dormant_share
from {{ ref('health_score') }} as h
join {{ ref('stg_pypi_packages') }} as p on p.package = h.package
where p.first_release_at is not null
group by 1
