# Locked lists

Written by the `record` workflow at the start of each quarter and never edited afterwards. The rules are in [docs/rules/forecast-record.md](../rules/forecast-record.md). The first list is due on 1 January 2027.

- `<date>.csv`: every signal's risk value for every package that day. Higher is more worrying; an empty cell means the signal cannot rank that package.
- `index.json`: when each list was locked, its SHA-256, and its result once graded.
- `<date>.outcomes.csv`: what happened to each package, added a year later.

A place on a list is not a statement that a package will be abandoned.
