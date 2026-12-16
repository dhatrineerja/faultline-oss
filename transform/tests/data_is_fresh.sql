{{ config(severity='warn') }}
-- Freshness. The GitHub backfill is a one-time history load and is not expected to be recent; the
-- 30-minute refresh keeps repos current. So check what must be recent: the PyPI snapshot (weekly
-- reload, warn after 14 days) and the newest incremental refresh read (warn after 2 days).
select 'pypi' as source, max(snapshot_date) as newest
from {{ ref('stg_pypi_packages') }}
having max(snapshot_date) < current_date - 14

union all

select 'refresh', cast(max(reached_at) as date)
from read_parquet('{{ lake_dir() }}/refresh_reach/**/*.parquet', hive_partitioning = false)
having cast(max(reached_at) as date) < current_date - 2
