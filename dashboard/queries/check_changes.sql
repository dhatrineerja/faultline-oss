select strftime(cast(seen_on as date), '%d %b %Y') as day, package, text
from faultline.changes where package is not null and package <> ''
    and cast(seen_on as date) >= current_date - interval 90 day
order by cast(seen_on as date) desc, package
