# Claims and the evidence for them

Each public claim about the pipeline, the exact rule that decides it, and the latest measurement. [ops/verify_claims.py](../../ops/verify_claims.py) measures all of them from live data (GitHub's run history, the saved run records in the private dataset, and CI), and the daily `claims-check` workflow runs it and fails if any claim fails.

```text
python ops/verify_claims.py                        # last 7 days (C1: last 24 hours)
python ops/verify_claims.py --since 2026-11-09T19:10   # a fixed window
```

A claim is PASS only when the measured number meets its rule. PENDING means the time has not passed yet, not that it failed.

| Claim | Rule |
| --- | --- |
| C1 Events load about every 30 minutes | In the last 24 hours, the median gap between runs is under 45 minutes, and the longest gap, including the time since the newest run started, is under 75 minutes |
| C2 No stretch over 6 hours without a good run, for 7 straight days | In the last 7 days, the longest gap is 6 hours or less |
| C3 Scores follow the live data | The refresh has reached to within 60 minutes of now |
| C4 Stays inside the free GraphQL allowance | Lowest headroom at least 1,500 points; no repo cut short |
| C5 The newest commit passes CI | The CI run for the head commit succeeded |

"About 30 minutes" allows one late or skipped start in a row, which leaves a gap of about an hour.

**Rule changed on 26 December 2026.** Until then no gap could pass 45 minutes, so a single skipped start failed the claim. That happened on 20 December (54 good runs in 24 hours, median gap 0.50 h, longest 1.00 h), and an hour was also the longest gap in the November week. The old rule promised more than a free scheduler delivers, so the claim was corrected, and the site and README now say "about". Two skipped starts in a row still fail it.

## Latest measurement: 15 December 2026, 11:03 UTC

| Claim | Result | Evidence |
| --- | --- | --- |
| C1 | **FAIL** | Last 24 hours: 16 good runs, median gap 1.50 h, longest 4.00 h |
| C2 | **PASS** | 6.98 of 7 days measured; 209 of 347 runs succeeded; longest gap 5.00 h (limit 6 h) |
| C3 | **PASS** | Refresh reached 10:16 UTC, 47 minutes before the check; 0 repos waiting |
| C4 | **PASS** | Lowest headroom 3,455 points over 120 refresh runs; no repo cut short |
| C5 | **PASS** | Commit 50c2b48: CI success |

**Reading it.** C1 and the low success rate (209 of 347) come from a Hugging Face storage problem: from 10 December the private dataset reached its 100 GB limit and about half of the runs failed to save. Squashing the dataset history on 15 December brought it to 1.4 GB, and runs succeed again; C1 should return to PASS 24 hours after the last failure. A second problem, the events job stopping early on the GitHub rate limit from 11 to 15 December, cleared on 15 December; it is described in the runbook, and C3 will fail until the re-read of every repo (about 8 hours from 12:00 UTC on 15 December) is finished. The 7-day week of 9 to 16 November, measured when the outside trigger was new, is also in the checkpoint document: 363 of 364 runs succeeded and the longest gap was 1.0 hour.

## Tests

| Check | Command | Result |
| --- | --- | --- |
| Python tests | `python -m pytest -q` | 24 passed |
| Lint | `ruff check src tests ops` | all checks passed |
| Data tests (dbt) | `dbt test --profiles-dir .` in `transform/` | 32 passed, 0 warnings, 0 errors |
| CI | `ci` workflow | success on every push to `main` |
| Site build in CI | `site` workflow | builds the 2,000-package dashboard; publishing is off until `PUBLISH_SITE` is set |

## Not covered by a test yet

- **Failure alerts:** the heartbeat ping is verified. A deliberately broken run that sends an alert, with the site keeping the last good data, has not been done.
- **Mobile load time:** page sizes are measured (the home page is about 196 KB); it has not been timed on a phone.

## Alert test

On 15 December 2026 at 18:47 UTC the owner started the `alert-test` workflow, which fails on purpose. The run went red and GitHub's failed-workflow email arrived in the owner's inbox. A real failure at 18:14 UTC (a data test failed while the re-read was still running) also stopped the site build, so the last good data stayed in place. The healthchecks.io heartbeat is a separate path and was not triggered.
