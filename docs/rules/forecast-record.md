# The forecast record

Written 26 December 2026, before the first list was locked.

The backtest looked at the past, and its results are now known, so nothing chosen after it can be tested on it fairly. This record tests the score on time that has not happened yet. At the start of each quarter every signal ranks the tracked packages, the ranking is committed to this public repository, and a year later it is graded by the same rules as the backtest, whatever it shows.

## Locking a list

- **When:** the 1st of January, April, July and October. If the job fails it tries again on the 2nd and 3rd. The first list is due on 1 January 2027.
- **Who is on it:** every tracked package that is not already abandoned: not archived on GitHub, not marked inactive on PyPI, and with a commit by a person or a release in the last 12 months. The score data must be at most 3 days old, otherwise nothing is locked.
- **What is saved:** `docs/record/<date>.csv` holds every signal's risk value for every package, so any cut-off can be checked later. The warning list is the top 5%, as in the backtest.
- **No edits:** a locked file is never changed. The commit date and the file's SHA-256, listed in `docs/record/index.json`, show when it was made and that it is the same file.

## Signals

| Name | What it ranks by |
| --- | --- |
| v1 | The published score, lowest first |
| last_commit | Days since the last commit by a person. The one to beat |
| last_release | Days since the last PyPI release |
| v2 | The average of a package's rank by last commit and by last release ([rules](score-v2.md)) |
| stars | Fewest GitHub stars, as they are on the day |
| tuned | The score with the weights the backtest fitted on its first five dates |
| v1_no_dependency_risk | v1 without the dependency-risk part, which did not help in the backtest |
| blend | The average of a package's position under `tuned` and under `last_commit`. Not fitted to anything |

`tuned`, `v1_no_dependency_risk` and `blend` are candidates for a second version of the score. They are not shown as scores anywhere on the site.

## Grading

Twelve months after a list is locked, each package is labelled with the backtest's own rule ([definitions](definitions.md)): abandoned if its repository was archived, its newest release is marked Inactive, or it had no release and no commit by a person in the whole year. Reported for each signal: how many warnings were right, how many abandoned packages were caught, and the area under the precision-recall curve. The share that a random list would get right is always shown next to them.

Packages that can no longer be checked, for example because the repository was deleted and nothing was released, are left out and counted.

## When v1 would be replaced

**Changed on 26 December 2026, before any list was locked.** The owner decided not to wait until 2028. A second version, written down in [score-v2.md](score-v2.md), is shown next to v1 as a separate recency score, and takes over the warnings if it passes a test on packages the backtest never used. It joins the lists as `v2` from the first one, next to v1, so this record still tests both on time that has not happened yet. If v1's warnings are right more often than v2's over the first four graded lists, by the interval rule below, the warnings go back to v1. (Result the same day, still before any list was locked: it [did not pass](../evidence/score-v2.md), so warnings stay on v1, and v2 is a candidate under the rule below.)

The original rule, which still applies to the other candidates:

A candidate replaces v1 only if, over the first four graded lists taken together, its warnings are right more often than v1's and the 95% interval for the difference (2,000 resamples of whole repositories) does not include zero. That is the end of 2028 at the earliest. If none does, v1 stays, or is withdrawn if it does not beat a random list.

## What it is not

A place on a list is not a statement that a package will be abandoned. In the backtest about three of every four v1 warnings were wrong. The lists exist to test the score, not to rate anyone's project.
