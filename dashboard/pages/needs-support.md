---
title: Needs support
hide_title: true
---

# Needs support

<div class="fl-call fl-reveal">

These packages have the **lowest scores**: little recent activity, slow replies, or no release for a long time. That is a prompt to look closer. It is not a verdict, and a finished, stable package can look quiet. Scores describe packages, never the people behind them.

</div>

```sql watch
select
  package,
  '/packages/' || package || '/' as link,
  score,
  status,
  confidence,
  release_recency_days as days_since_release,
  is_archived,
  is_inactive
from faultline.scores
where score is not null
order by score asc
limit 50
```

<DataTable data={watch} link=link rows=25>
  <Column id=package />
  <Column id=score fmt="0.0" />
  <Column id=status />
  <Column id=confidence />
  <Column id=days_since_release title="Days since release" />
  <Column id=is_archived title="Archived" />
  <Column id=is_inactive title="Not active on PyPI" />
</DataTable>

Low-confidence scores rest on only two measures.
