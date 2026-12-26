select package, switched_to, cast(publishers as integer) as publishers
from faultline.switches where cast(known as varchar) <> 'true'
order by package, publishers desc
