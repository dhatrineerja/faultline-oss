-- Each package's weakest-link path must have every step from 1 to its length, with none missing.
select package, count(*) as steps, max(step) as last_step
from {{ ref('int_weak_link') }}
group by package
having count(*) <> max(step) or min(step) <> 1
