-- Blast radius: how many tracked packages have this package anywhere in their dependency tree,
-- and how many depend on it directly.
select
    dep as package,
    count(distinct package) as dependents_total,
    count(distinct package) filter (where depth = 1) as dependents_direct
from {{ ref('int_dep_depth') }}
group by dep
