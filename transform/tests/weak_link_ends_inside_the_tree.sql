-- The weakest link must be a package that really is in the dependency tree of the package it is
-- shown for, at the depth where the path ends.
select w.package, w.dep, w.step
from {{ ref('int_weak_link') }} as w
join (select package, max(step) as last_step from {{ ref('int_weak_link') }} group by package) as e
    on e.package = w.package and e.last_step = w.step
left join {{ ref('int_dep_depth') }} as d on d.package = w.package and d.dep = w.dep
where d.dep is null
