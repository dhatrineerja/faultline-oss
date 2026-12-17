-- Maintainer concentration across packages (graph-model.md, decision 2). For each tracked package
-- whose repo relies on a few core maintainers: how many OTHER repositories with a widely used
-- package share at least one of those maintainers. Only the count leaves this query; no person
-- does. Core maintainers are the same people bus factor counts. Commits with no GitHub login are
-- left out, because the same author name in two repos may be two different people.
with counts as (
    select c.repo, c.person, count(*) as n
    from {{ ref('stg_gh_commits') }} as c
    cross join {{ ref('int_params') }} as p
    where c.person is not null and not {{ is_bot('coalesce(c.author_login, c.author_name)') }}
      and c.committed_at < p.end_ts
    group by c.repo, c.person
),

running as (
    select
        repo,
        person,
        n,
        sum(n) over (partition by repo order by n desc, person) as running_total,
        sum(n) over (partition by repo) as total
    from counts
),

core as (
    select repo, person
    from running
    where running_total - n < 0.5 * total
      and total >= {{ var('min_commits_for_bus_factor') }}
    qualify count(*) over (partition by repo) <= 3  -- "a few" = bus factor of 3 or less
),

widely_used as (
    select distinct k.repo
    from {{ ref('stg_packages') }} as k
    join {{ ref('int_dependents') }} as d on d.package = {{ norm('k.package') }}
    where d.dependents_total >= 10
),

shared as (
    select a.repo, count(distinct b.repo) as other_repos
    from core as a
    join core as b on b.person = a.person and b.repo <> a.repo
    join widely_used as w on w.repo = b.repo
    where a.person not like 'name:%'
    group by a.repo
)

select
    k.package,
    coalesce(s.other_repos, 0) as shared_maintainer_repos
from {{ ref('stg_packages') }} as k
join (select distinct repo from core) as c on c.repo = k.repo
left join shared as s on s.repo = k.repo
