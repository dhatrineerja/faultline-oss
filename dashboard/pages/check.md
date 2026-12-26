---
title: Check my project
hide_title: true
queries:
  - check_rows.sql
  - check_changes.sql
  - check_moves.sql
---

# Check my project

Paste your `requirements.txt` to see which of your dependencies might need attention, and where the weakest link in each one is. Versions are ignored: this is about how each project is doing now.

<ProjectCheck data={check_rows} changes={check_changes} moves={check_moves} />
