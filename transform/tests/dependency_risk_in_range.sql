-- Dependency risk must be 0 to 100, and the score may only move away from the own score when the
-- dependency term or an open advisory is in it. Returns the offending rows.
select package, score, own_score, dependency_risk, graph_terms_included
from {{ ref('health_score') }}
where dependency_risk < 0 or dependency_risk > 100
   or (not graph_terms_included and coalesce(open_advisories, 0) = 0 and score is distinct from own_score)
