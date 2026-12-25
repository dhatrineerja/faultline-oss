---
title: Packages
hide_title: true
---

# Packages

Search any of the 2,000 tracked packages. Select a row for its full breakdown. The health score is about how a project is run; the recency score only about how lately it was worked on. [Why two scores](/score/)

```sql all_packages
select
  package,
  '/packages/' || package || '/' as link,
  score,
  recency_score,
  status,
  confidence,
  release_recency_days as days_since_release,
  repo
from faultline.scores
order by package
```

<DataTable data={all_packages} link=link search=true rows=25>
  <Column id=package />
  <Column id=score title="Health score" fmt="0.0" />
  <Column id=recency_score title="Recency score" fmt="0.0" />
  <Column id=status />
  <Column id=confidence />
  <Column id=days_since_release title="Days since release" />
  <Column id=repo />
</DataTable>
