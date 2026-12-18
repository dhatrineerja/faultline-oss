-- A package is only listed as "released again" after at least two years without a release.
select package, silent_days from {{ ref('site_returned') }} where silent_days < 730
