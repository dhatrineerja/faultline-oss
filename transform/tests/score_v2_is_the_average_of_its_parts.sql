-- Version 2 must be exactly the average of the two ranks shown next to it. Returns offending rows.
{% if var('score_formula_version') == 'v2' %}
select package, score, pct_last_commit, pct_release_recency
from {{ ref('health_score') }}
where score is distinct from round(
    coalesce((pct_last_commit + pct_release_recency) / 2, pct_last_commit, pct_release_recency), 1)
  and status != 'unmapped'
{% else %}
select 1 where false
{% endif %}
