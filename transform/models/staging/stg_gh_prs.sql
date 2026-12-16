-- Pull requests: the newest backfill snapshot, with the incremental refresh rows merged in.
-- A pull request read again later keeps its row with the newest updated_at (a later run wins a tie).
with backfill as ({{ with_snapshot('backfill/prs') }}),

merged as (
    select * exclude (snapshot_date), 0 as src, '' as filename
    from backfill
    where snapshot_date = (select max(snapshot_date) from backfill)

    union all by name

    select *, 1 as src from ({{ refresh_rows('prs') }})
),

src as (
    select *
    from merged
    qualify row_number() over (
        partition by tracked_repo, number order by updated_at desc, src desc, filename desc
    ) = 1
)

select
    tracked_repo as repo,
    number,
    cast(created_at as timestamp) as created_at,
    cast(updated_at as timestamp) as updated_at,
    cast(merged_at as timestamp) as merged_at,
    cast(closed_at as timestamp) as closed_at,
    state,
    is_draft,
    author,
    merged_by,
    first_comments,
    first_reviews
from src
-- Keep only repos that have a backfill record. A repo that the refresh can read but the backfill
-- could not (config/unmapped.csv lists one) stays out until it is backfilled, so a pull request
-- never points at a repo the repos table does not know.
where tracked_repo in (select repo from {{ ref('stg_gh_repos') }})
