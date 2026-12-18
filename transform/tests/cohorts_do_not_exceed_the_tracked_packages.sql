select sum(packages) as in_cohorts, (select count(*) from {{ ref('health_score') }}) as tracked
from {{ ref('site_cohorts') }}
having sum(packages) > (select count(*) from {{ ref('health_score') }})
