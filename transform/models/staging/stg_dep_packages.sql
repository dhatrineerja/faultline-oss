-- Tracked packages that deps.dev answered for in the newest load (found = their tree is known).
with src as ({{ with_snapshot('depsdev/packages') }})

select {{ norm('package') }} as package, found, node_count, edge_count
from src
where snapshot_date = (select max(snapshot_date) from src)
