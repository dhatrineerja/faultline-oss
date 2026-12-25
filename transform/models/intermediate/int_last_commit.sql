-- Days since each repository's last commit by a person, as of the end of the as_of day.
-- The loaded commits go back about six months. A repository with none by a person in that time has
-- an older one: its newest commit of any kind (repo_meta) if that is older than everything loaded,
-- otherwise the day the loaded commits begin, which is the most recent it can have been.
-- Version 1 does not use this, and the backtest's past lakes have no repo_meta, so it is empty there.
{% if var('score_formula_version') == 'v1' %}
select cast(null as varchar) as repo, cast(null as bigint) as value where false
{% else %}
with loaded as (
    select
        c.repo,
        min(c.committed_at) as oldest,
        max(c.committed_at) filter (
            where not {{ is_bot('coalesce(c.author_login, c.author_name)') }}
        ) as newest_by_person
    from {{ ref('stg_gh_commits') }} as c
    cross join {{ ref('int_params') }} as p
    where c.committed_at < p.end_ts
    group by c.repo
),

meta as (
    select tracked_repo as repo, cast(last_commit_at as timestamp) as newest
    from read_parquet('{{ lake_dir() }}/repo_meta/*/*.parquet', filename = true)
    where found
    qualify row_number() over (partition by tracked_repo order by filename desc) = 1
)

select
    r.repo,
    date_diff('day', cast(coalesce(l.newest_by_person, least(m.newest, coalesce(l.oldest, m.newest))) as date),
              cast(p.end_ts as date)) as value
from {{ ref('stg_gh_repos') }} as r
cross join {{ ref('int_params') }} as p
left join loaded as l on l.repo = r.repo
left join meta as m on m.repo = r.repo
{% endif %}
