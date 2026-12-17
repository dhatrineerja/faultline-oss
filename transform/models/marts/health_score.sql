-- Health score v1, one row per tracked package: the own score (six components, int_own_score)
-- plus the dependency term at its weight. The dependency term enters as health, 100 minus the
-- dependency risk (definitions.md). Where it is missing (no dependency data, or every dependency
-- is outside the tracked set) the score is the own score and graph_terms_included is false.
-- Open vulnerabilities arrive later in Stage 4 and are not in the score yet.
{% set w = var('weights') %}

with own as (
    select * from {{ ref('int_own_score') }}
),

joined as (
    select
        o.*,
        case when r.package is not null and (r.dependencies_total = 0 or r.dependencies_scored > 0)
            then 100 - r.dependency_risk end as dependency_health,
        coalesce(r.dependencies_total, 0) as dependencies_total,
        r.dependency_risk,
        coalesce(d.dependents_total, 0) as dependents_total,
        coalesce(d.dependents_direct, 0) as dependents_direct
    from own as o
    left join {{ ref('int_dep_risk') }} as r on r.package = regexp_replace(lower(o.package), '[-_.]+', '-', 'g')
    left join {{ ref('int_dependents') }} as d on d.package = regexp_replace(lower(o.package), '[-_.]+', '-', 'g')
)

select
    package,
    repo,
    as_of,
    formula_version,
    status,
    case
        when score is null then null
        when dependency_health is not null
            then round((weighted_sum + dependency_health * {{ w['dependency_risk'] }})
                       / (weight_used + {{ w['dependency_risk'] }}), 1)
        else score
    end as score,
    confidence,
    n_components,
    score is not null and dependency_health is not null as graph_terms_included,
    is_archived,
    is_inactive,
    maintainer_activity,
    contributor_retention,
    responsiveness_hours,
    pr_flow,
    release_recency_days,
    bus_factor,
    pct_maintainer_activity,
    pct_contributor_retention,
    pct_responsiveness,
    pct_pr_flow,
    pct_release_recency,
    pct_bus_factor,
    score as own_score,
    dependencies_total,
    round(dependency_risk, 1) as dependency_risk,
    dependents_total,
    dependents_direct
from joined
