# Stage 1 checkpoint: 7 straight days of runs

The one Stage 1 checkpoint that can only be met by waiting: the 30-minute refresh keeps running on its own for a week, with no data lost or doubled.

## What the plan requires

[PLAN.md](../../PLAN.md), section 11.1, Stage 1: the first full load completes across the rate limit; the 6-month backfill covers at least 95% of tracked repositories; **7 straight days of runs**; re-running gives identical row counts; unchanged repositories cost no rate limit.

## Result

| Checkpoint item | Status | Evidence |
| --- | --- | --- |
| First full load completes across the rate limit | Met | 1,642 of 1,647 repos loaded; the other five are in [config/unmapped.csv](../../config/unmapped.csv) |
| 6-month backfill covers at least 95% of repos | Met | 1,643 of 1,647 repos (99.8%), 33 shards, about 11,000 GraphQL points |
| Re-running gives identical row counts | Met | Unit tests for the partition merge and the shard writer; a re-run of the same repos added no events |
| Unchanged repos cost no rate limit | Met | On a re-run of 60 repos, 55 answered "unchanged" (HTTP 304), which GitHub does not count |
| **7 straight days of runs** | **Pass, with one documented exception** | See the measurement below. Decision of 15 December 2026: the GitHub `startup_failure` does not count |

### The 7-day measurement

Window: 9 November 2026 19:10 UTC to 16 November 2026 19:10 UTC, with the refresh started every 30 minutes by an outside scheduler (cron-job.org) and GitHub's own schedule as a backup. Measured with `python ops/check_stage1.py --start 2026-11-09T19:10 --end 2026-11-16T19:10`.

| Measure | Value |
| --- | --- |
| Runs completed | 364 (336 expected at every 30 minutes) |
| Successful / failed | 363 / 1 |
| Longest stretch without a successful run | 1.0 h |
| Runs that stopped early on the rate limit | 0 |
| Lowest rate-limit headroom seen | 4,112 calls |
| Repos with a gap (more events than one run could fetch) | 5 |
| Stored events / distinct ids | 1,927,539 / 1,927,539 |

| Pass criterion | Result |
| --- | --- |
| 7 days elapsed | PASS |
| No stretch over 6 hours without a successful run | PASS (longest 1.0 h) |
| No duplicate event ids in the lake | PASS on the November data (1,927,539 events, all distinct). Measured on 16 December with the later data: 2,039,869 events, 2,039,868 distinct. The one repeated id (`23644365778`) is on two different events, a push to python-telegram-bot on 11 October and a pull request event on lancedb on 16 December, so it is an id collision and not a retry that stored an event twice |
| No failed runs | **Exception accepted**: one run failed on 11 November at 20:30 UTC with `startup_failure`, meaning GitHub did not start the workflow, so none of the pipeline's steps ran |
| Saved state covers every loadable repo (1,642) | **PASS** when re-measured on 16 December after the re-read: 1,644 repos with saved state. On 15 December, in the middle of the December problem described below, it had listed 1,531 |

### Why an outside scheduler runs the refresh

Run on GitHub's own 30-minute schedule alone, the refresh started about every 6 hours (longest gap 10.2 h over the first 7 days), and 18 busy repositories lost events because the Events API keeps only the latest 300 per repository. The outside trigger brought the longest gap to 1.0 hour. See [ops/runbook.md](../../ops/runbook.md).

### Known problem after the window

From 10 December 2026 the dataset reached the Hugging Face private storage limit and about half of the refresh runs failed; it was fixed on 15 December by squashing the history (see the runbook). From 11 December the events job also stopped early on the GitHub rate limit, reading about 13 of 1,647 repos per run, so event data for 10 to 13 December is incomplete for busy repos. It cleared on 15 December; every repo was queued to be read again directly from GraphQL, and a rate-limited run now fails visibly (see the runbook). Neither problem is part of the 9 to 16 November measurement.

## How "7 straight days" is judged

[ops/check_stage1.py](../../ops/check_stage1.py) reads the run history from GitHub, the saved run records and the stored events from the private Hugging Face dataset, and prints a pass or fail for each criterion above. The 6-hour limit is a limit chosen for this script, not stated in the plan. It exits with code 0 only if every criterion passes. The first run downloads about 1,500 small files and takes several minutes; later runs reuse a local cache in `data/checkpoint_cache/`.

The daily `claims-check` workflow applies the same 6-hour rule to the last 7 days and the 30-minute rule to the last 24 hours; see [claims-evidence.md](claims-evidence.md).

## What closes the checkpoint

Decision (owner, 15 December 2026): a `startup_failure` caused by GitHub, where no step of the pipeline ran, does not count as a failed run. The gap it caused was 1.0 hour, well inside the 6-hour limit. The daily rolling claims check keeps watching for any further gap.
