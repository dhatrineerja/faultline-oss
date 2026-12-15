# Data licence and upstream terms

Decided 2 November 2026. This is a project decision based on the upstream terms read on that date, not legal advice. Re-read the sources before any change to what is published.

## Decision

| What | Licence or rule |
| --- | --- |
| Code | Apache-2.0 (see [LICENSE](../../LICENSE)) |
| Published dataset: package-level scores, component values, formula versions, advisory counts | CC BY 4.0, with the attribution notice below |
| Raw lake: GitHub events, pull requests, issues and commits, which contain GitHub usernames | Not published. The Hugging Face dataset that holds it stays private |

GH Archive is not used (see the plan, section 14). Only package-level results are published. Per-person data stays private, which also keeps to the plan's rule against scoring or ranking individual maintainers.

## What each source allows

| Source | Terms found | What it means here |
| --- | --- | --- |
| GitHub API | API terms bar downloading data for spamming or for selling users' personal information. Public repository content may be used by third parties (Terms of Service D.5 and D.8) | Fine to compute and publish package-level metrics. Do not publish usernames or per-person data |
| PyPI | No metadata licence stated. The Terms of Service warn that abusive or excessively frequent API use can lead to suspension and that API tokens may not be shared to get around rate limits | Fine to publish derived facts. Keep requests polite and cache them |
| deps.dev | Generated data is CC BY 4.0. Aggregated data keeps its source's terms. The API is under the Google API Terms of Service, and clients may cache data. No quotas stated | CC BY 4.0 on our derived dataset is compatible. No quotas are stated and the planned load is small, so pace requests and cache results; email depsdev@google.com only if blocked or if the tracked set grows far larger |
| OSV | Each source has its own licence: mostly CC BY 4.0 or CC0, but some sources are CC BY-SA 4.0 or CC BY-NC-ND 4.0 | Only Python-ecosystem advisories (PyPI and GitHub Advisory Database, both CC BY 4.0) are used. Publish counts, not copied advisory text |

## Attribution notice (to appear on the dataset card and the site)

Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the PyPI and GitHub Advisory sources). Package scores by Faultline (Dhatri Neerja), CC BY 4.0.

## Status

Licence confirmed 15 December 2026: CC BY 4.0, credited to "Faultline (Dhatri Neerja)".

1. Done: a separate dataset for the derived tables (`faultline-scores`) with the licence and notice on its card. `ops/publish_dataset.py` builds it from the scores and refuses to write any column that could identify a person. The site workflow refreshes it after each good build. The raw lake stays private.
2. Done: the notice is on the dataset card, the About page and the README.
3. Open (owner's step): change `faultline-scores` from private to public on Hugging Face, after checking its files once.
