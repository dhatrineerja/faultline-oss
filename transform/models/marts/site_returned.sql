{{ config(materialized='table') }}
-- Anomaly flag: packages with a release in the last 180 days that came after at least two years
-- with no release at all. Often good news (someone picked it up again), and worth a look before
-- upgrading (a long-idle name is also what an account takeover looks like).
with releases as (
    select
        package,
        version,
        cast(uploaded_at as timestamp) as uploaded_at,
        lag(cast(uploaded_at as timestamp)) over (partition by package order by cast(uploaded_at as timestamp)) as previous
    from {{ ref('stg_pypi_releases') }}
    where not yanked
),

now_ as (
    select max(as_of) as as_of from {{ ref('health_score') }}
)

select
    r.package,
    r.version,
    cast(r.uploaded_at as date) as released_on,
    cast(r.previous as date) as previous_release_on,
    date_diff('day', r.previous, r.uploaded_at) as silent_days
from releases as r, now_
where date_diff('day', r.previous, r.uploaded_at) >= 730
    and cast(r.uploaded_at as date) > now_.as_of - 180
qualify row_number() over (partition by r.package order by r.uploaded_at desc) = 1
