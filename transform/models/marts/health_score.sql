-- The health score, one row per tracked package. Both versions are computed, and the variable
-- score_formula_version says which one is published as `score`.
--   v2: last commit and last release (int_score_v2, docs/rules/score-v2.md)
--   v1: kept as score_v1, so the forecast record can go on testing it. The rest of this note is v1.
-- V1 is the own score (six components, int_own_score) plus the dependency term at its weight. The dependency term enters as health, 100 minus the
-- dependency risk (definitions.md). Where it is missing (no dependency data, or every dependency
-- is outside the tracked set) the dependency term is left out and graph_terms_included is false.
-- Open vulnerabilities are a penalty only: a package with an unfixed advisory on its newest release
-- gets the term at health 0; a package with none does not get the term at all.
{% set w = var('weights') %}
{% set v2 = var('score_formula_version') != 'v1' %}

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
        coalesce(d.dependents_direct, 0) as dependents_direct,
        v.open_advisories,
        case when v.open_advisories > 0 then {{ w['open_vulnerabilities'] }} else 0 end as vulnerability_weight
    from own as o
    left join {{ ref('stg_osv') }} as v on v.package = {{ norm('o.package') }}
    left join {{ ref('int_dep_risk') }} as r on r.package = regexp_replace(lower(o.package), '[-_.]+', '-', 'g')
    left join {{ ref('int_dependents') }} as d on d.package = regexp_replace(lower(o.package), '[-_.]+', '-', 'g')
),

old as (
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
                       / (weight_used + {{ w['dependency_risk'] }} + vulnerability_weight), 1)
        when vulnerability_weight > 0
            then round(weighted_sum / (weight_used + vulnerability_weight), 1)
        else score
    end as score_v1,
    confidence as confidence_v1,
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
    dependents_direct,
    open_advisories
from joined
)

select
    o.package,
    o.repo,
    o.as_of,
    o.formula_version,
    {% if v2 -%}
    case
        when o.status in ('unmapped', 'dormant') and (o.status = 'unmapped' or n.score is not null)
            then o.status
        when n.score is null then 'insufficient_data'
        else 'scored'
    end as status,
    n.score,
    case when n.score is null then null when n.n_parts = 2 then 'normal' else 'low' end as confidence,
    {%- else -%}
    o.status,
    o.score_v1 as score,
    o.confidence_v1 as confidence,
    {%- endif %}
    n.last_commit_days,
    n.pct_last_commit,
    o.* exclude (package, repo, as_of, formula_version, status)
from old as o
left join {{ ref('int_score_v2') }} as n on n.package = o.package
