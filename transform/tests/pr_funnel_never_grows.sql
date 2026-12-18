-- Each stage of the pull request funnel is a subset of the one before it.
select a.stage, a.pull_requests, b.pull_requests as next_count
from {{ ref('site_pr_funnel') }} as a
join {{ ref('site_pr_funnel') }} as b on b.step = a.step + 1
where b.pull_requests > a.pull_requests
