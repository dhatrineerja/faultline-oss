---
title: Packages
hide_title: true
---

# Packages

Search any of the 2,000 tracked packages. Select a row for its full breakdown.

```sql all_packages
select
  package,
  '/packages/' || package || '/' as link,
  score,
  status,
  confidence,
  release_recency_days as days_since_release,
  repo
from faultline.scores
order by package
```

<DataTable data={all_packages} link=link search=true rows=25>
  <Column id=package />
  <Column id=score fmt="0.0" />
  <Column id=status />
  <Column id=confidence />
  <Column id=days_since_release title="Days since release" />
  <Column id=repo />
</DataTable>
