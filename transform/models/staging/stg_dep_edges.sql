-- Dependency links from deps.dev, newest load only. Names are put in PyPI's normal form so they
-- join to the tracked packages. One row per (tracked package, from, to) in that package's tree.
with src as ({{ with_snapshot('depsdev/edges') }})

select
    {{ norm('package') }} as package,
    {{ norm('from_dep') }} as from_dep,
    {{ norm('to_dep') }} as to_dep
from src
where snapshot_date = (select max(snapshot_date) from src)
