# Search check (18 December 2026)

The plan's Stage 5 checkpoint asks for written test queries with sensible top results. Each query below was written with its list of acceptable answers before it was run. A query passes if one acceptable package is in the top 3 of the search page's ranking (`dashboard/components/search.js`), run against the 2,000 tracked packages.

Three sets were used so that tuning could be told apart from real performance:

| Set | Written | First run | After changes |
| --- | --- | --- | --- |
| A, 20 queries | Before the first run | 15 of 20 | 20 of 20 (the changes were made while looking at these failures) |
| B, 10 queries | Before any change | 8 of 10 | 8 of 10 (the failures were looked at, so B is partly tuned too) |
| C, 10 queries | After B was spent, before the last change | not run before | **6 of 10** (never tuned on) |

Changes made: words count for more when few packages use them; a start-of-word match inside a long name ("fast" in "fastjsonschema") no longer counts as a name match; a package that matches only one of the important words is still shown, and says "matches 1 of your 2 words"; everyday filler words are ignored; popularity counts for more.

**What it can and cannot do.** On queries it was not tuned on it finds an acceptable package in the top three about 70% of the time (14 of 20 across sets B and C, counting B as it was after the changes). The misses are mostly cases where the right package's description never uses the words people search with: `celery` is described as "Distributed Task Queue" and never says "message", and `networkx` never says "graph library". Keyword search cannot fix that. Meaning-based search can, and the embedding model already used for similar packages is the way to do it.

## Queries

A: http client, parse yaml, date parsing, web framework, unit testing, code formatter, dataframe, read pdf, retry failed calls, progress bar, command line interface, fast json, asynchronous http, database orm, redis client, image processing, data validation, cryptography, linter, machine learning.

B: send email, web scraping, environment variables, markdown, timezone, jwt token, aws sdk, excel files, plotting, template engine.

C: parse html, rate limiting, password hashing, mocking in tests, message queue, graph library, natural language, geospatial, ssh connection, compression.

C results: passed rate limiting, password hashing, mocking in tests, natural language, geospatial, compression. Failed parse html (top three were dateparser, htmldate, markdown), message queue, graph library, ssh connection.

## Meaning-based search, added 21 December 2026 (opt-in)

An embedding model (BAAI/bge-small-en-v1.5) finds packages close in meaning to the query. It is merged with the word search by reciprocal rank fusion (a package scores 1/(60 + position) in each list; nothing tuned). Same 40 queries, top 3, a pass if an acceptable package is in it:

| Method | Set A (20, tuned on) | Set B (10) | Set C (10, never tuned) | B + C |
| --- | --- | --- | --- | --- |
| Words only | 20 | 8 | 6 | 14 of 20 |
| Meaning only | 20 | 8 | 8 | 16 of 20 |
| Both, fused 1:1 | 20 | 9 | 10 | 19 of 20 |

Choosing among five fusion weights was done on these same sets, so 19 of 20 is slightly optimistic; the plain 1:1 setting was the first one tried. The browser pipeline (the 8-bit model, 8-bit vectors, the page's own search code) was then run end to end: 39 of 40 with a minimum similarity of 0.5. Queries with no real meaning ("asdf qwerty zzz", "banana", "tax law") still returned 50 packages, so the minimum was raised to 0.7, set from where such queries top out (about 0.68) and real ones start (about 0.77), not from the pass rate. After that: 40 of 40, and those queries return nothing. The weak spot of a small sample remains: expect fewer misses than words alone, not none.

Cost: about 50 MB downloaded once (34 MB model plus the runtime), only after a visitor clicks "Try smarter search". Nothing typed leaves the browser.
