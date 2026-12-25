{{ config(materialized='table') }}
-- The path to the weakest dependency of each package: the lowest score, counting less per step.
-- It is shown on the site and, since version 2, is not part of the score.
-- This finds that dependency (nearest, then first by name, on a tie) and walks back from it to the
-- package, one shortest step at a time. One row per step; step 1 is a direct dependency and the
-- last step is the weakest link itself.
with recursive own as (
    select {{ norm('package') }} as key, score as own_health
    from {{ ref('int_own_score' if var('score_formula_version') == 'v1' else 'int_score_v2') }}
    where score is not null
),

weakest as (
    select d.package, d.dep, d.depth
    from {{ ref('int_dep_depth') }} as d
    join own as o on o.key = d.dep
    where o.own_health < 100
    qualify row_number() over (
        partition by d.package
        order by (100 - o.own_health) * pow({{ var('dependency_depth_discount') }}, d.depth - 1) desc,
            d.depth, d.dep
    ) = 1
),

-- for every package in a tree, the step before it on a shortest path
parents as (
    select e.package, e.to_dep as node, min(e.from_dep) as parent
    from {{ ref('stg_dep_edges') }} as e
    join {{ ref('int_dep_depth') }} as child
        on child.package = e.package and child.dep = e.to_dep
    left join {{ ref('int_dep_depth') }} as up
        on up.package = e.package and up.dep = e.from_dep
    where (child.depth = 1 and e.from_dep = e.package) or up.depth = child.depth - 1
    group by e.package, e.to_dep
),

walk as (
    select package, dep as node, depth as step from weakest

    union all

    select w.package, p.parent, w.step - 1
    from walk as w
    join parents as p on p.package = w.package and p.node = w.node
    where w.step > 1
)

select package, step, node as dep from walk
