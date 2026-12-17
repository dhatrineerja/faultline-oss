{{ config(materialized='table') }}
-- Shortest distance from each tracked package to every package in its dependency tree
-- (1 = direct dependency). Walks the links of that package's own tree only. "union" (not "union
-- all") drops repeated (package, dep, depth) rows at each step, so a tree with many paths to the
-- same package does not blow up.
with recursive walk as (
    select package, to_dep as dep, 1 as depth
    from {{ ref('stg_dep_edges') }}
    where from_dep = package

    union

    select w.package, e.to_dep, w.depth + 1
    from walk as w
    join {{ ref('stg_dep_edges') }} as e on e.package = w.package and e.from_dep = w.dep
    where w.depth < 12
)

select package, dep, min(depth) as depth
from walk
where dep <> package
group by package, dep
