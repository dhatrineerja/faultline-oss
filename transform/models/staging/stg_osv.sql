-- Open advisories on each tracked package's newest release, from the newest OSV load.
with src as ({{ with_snapshot('osv/packages') }})

select {{ norm('package') }} as package, open_advisories
from src
where snapshot_date = (select max(snapshot_date) from src) and found
