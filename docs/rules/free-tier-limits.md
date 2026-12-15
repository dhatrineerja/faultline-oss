# Free-tier limits check

The Stage 0 gate needs every limit confirmed in each provider's own dashboard or pricing page. The "Plan figure" column is what the plan assumed. On 2 November 2026 the owner confirmed in each provider's dashboard that the services are free to use, without recording the exact figures. Add the figures and dates below when convenient. Measured so far: the GitHub REST allowance is 5,000 calls an hour and GraphQL 5,000 points an hour (observed in API responses), and the lake is about 101 MB in the Hugging Face dataset.

| Service | Plan figure | Confirmed figure | Checked on |
| --- | --- | --- | --- |
| GitHub API | 5,000 calls an hour with a personal token | Measured: 5,000 REST calls an hour and a separate GraphQL allowance of 5,000 points an hour. Headroom after a full refresh run at 100 repos: about 4,300 to 4,700 calls | 2026-12-15 |
| GitHub Actions | Schedules can start late; can be switched off after long repo inactivity | Measured: with the external 30-minute trigger, more than 1,665 successful refresh runs since 9 November, longest gap 5.0 hours (10 December). GitHub's own schedule alone was unreliable (4 runs in 15 hours). One `startup_failure` on 11 November | 2026-12-15 |
| Hugging Face dataset | Check dataset size guidance | Measured: private storage limit is 100 GB and counts every old file version. The lake reached 99.94 GB on 10 December and refresh runs failed with a 403; a history squash brought it to 1.39 GB, and a weekly squash now prevents a repeat | 2026-12-15 |
| Hugging Face Spaces | 2 vCPU, 16 GB; sleeps after 48 h idle; disk not persistent | Free tier confirmed by owner; figure not recorded | 2026-11-02 |
| Neo4j AuraDB Free | 50,000 nodes, 175,000 relationships; pauses after 3 idle days | Free tier confirmed by owner; figure not recorded | 2026-11-02 |
| Neon Postgres | About 500 MB storage (unconfirmed in the plan) | Free tier confirmed by owner; figure not recorded | 2026-11-02 |
| Vercel | Rebuild after each refresh | Free tier confirmed by owner; figure not recorded | 2026-11-02 |
| deps.dev | No quotas stated in the docs; keep requests gentle | Free tier confirmed by owner; figure not recorded | 2026-11-02 |
