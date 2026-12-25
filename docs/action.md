# Faultline dependency check (GitHub Action)

Reads your repository's Python dependency files, compares them with Faultline's public scores, and reports the packages worth a second look. It only reports, unless you ask it to fail.

```yaml
name: Dependency check
on:
  pull_request:
  schedule:
    - cron: "0 7 * * 1"
permissions:
  contents: read
  pull-requests: write
  issues: write
jobs:
  faultline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: dhatrineerja/faultline-oss/action@main
        with:
          comment: "true"      # on pull requests, comment on packages the PR adds
          open-issue: "true"   # on other runs, keep one issue up to date
          fail-on: ""          # e.g. "archived,advisory" to fail the job
```

## What it reads

`requirements*.txt`, `pyproject.toml` (project, optional and group dependencies, Poetry), `uv.lock` and `poetry.lock`.

## What it reports

For each package Faultline tracks: archived, inactive, an open security advisory, or low maintenance activity. A package marked "possibly stable" (finished, widely used, no advisories) is not flagged for low activity.

On pull requests it only looks at packages the pull request adds, so it does not nag about what was already there.

## What it does not do

- It covers the 2,000 most downloaded packages; the rest are listed as "not checked".
- A flag is a reason to look, not proof something is wrong. It makes no prediction.
- Nothing from your repository is sent anywhere: the scores file is downloaded and the matching happens in the job.

`fail-on` accepts `archived`, `inactive`, `advisory`, `low-activity`. The default is empty, so the check never fails a build on its own.

Run it locally: `python action/faultline_check.py --root . --out report.md`.

## Get an email

Set `open-issue: "true"` and run it on a schedule, as in the example above. The first report opens an issue, and later runs add a comment only when they find something new. GitHub emails both to everyone who watches the repository, if their GitHub notification settings allow email. Nothing else is needed, and no address is given to Faultline.

## Chat message (Slack or Discord)

Keep an incoming-webhook URL in a repository secret and pass it in:

```yaml
- uses: dhatrineerja/faultline-oss/action@main
  with:
    webhook-url: ${{ secrets.FAULTLINE_WEBHOOK }}
```

A short message is posted only when something is worth a look. The URL is never printed, must start with `https://`, and a failed post never fails your build. Faultline stores nothing: the message goes from your job straight to your chat tool.
