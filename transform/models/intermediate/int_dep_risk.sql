-- Dependency risk per tracked package (definitions.md):
--   DepRisk(p) = max over its dependencies d of (100 - OwnHealth(d)) * 0.6^(depth(d) - 1)
-- Only dependencies that are tracked and have an own score count (decision 1 in graph-model.md).
-- A package with no dependencies has risk 0 (decision 4). A package whose dependencies are all
-- outside the tracked set has no value: the term is left out for it.
with loaded as (
    select package from {{ ref('stg_dep_packages') }} where found
),

own as (
    select {{ norm('package') }} as key, score as own_health
    from {{ ref('int_own_score') }}
    where score is not null
),

per_dep as (
    select
        d.package,
        d.dep,
        d.depth,
        o.own_health,
        (100 - o.own_health) * pow({{ var('dependency_depth_discount') }}, d.depth - 1) as risk
    from {{ ref('int_dep_depth') }} as d
    left join own as o on o.key = d.dep
),

agg as (
    select
        package,
        count(*) as dependencies_total,
        count(own_health) as dependencies_scored,
        max(risk) as dependency_risk
    from per_dep
    group by package
)

select
    l.package,
    coalesce(a.dependencies_total, 0) as dependencies_total,
    coalesce(a.dependencies_scored, 0) as dependencies_scored,
    case when a.package is null then 0 else a.dependency_risk end as dependency_risk
from loaded as l
left join agg as a on a.package = l.package
