{{ config(materialized='table') }}
-- The recency score (docs/rules/score-v2.md): the plain average of two ranks from 0 to 100, how
-- recently a person committed to the repository and how recently the package released. A package
-- with only one of them is scored on that one; with neither it has no score.
with repo_rank as (
    select repo, value as last_commit_days,
        {{ pct('value', lower_is_better=true) }} as pct_last_commit
    from {{ ref('int_last_commit') }}
)

select
    o.package,
    c.last_commit_days,
    c.pct_last_commit,
    (c.pct_last_commit is not null)::int + (o.pct_release_recency is not null)::int as n_parts,
    round(case
        when c.pct_last_commit is null then o.pct_release_recency
        when o.pct_release_recency is null then c.pct_last_commit
        else (c.pct_last_commit + o.pct_release_recency) / 2
    end, 1) as recency_score
from {{ ref('int_own_score') }} as o
left join repo_rank as c on c.repo = o.repo
where o.status != 'unmapped'
