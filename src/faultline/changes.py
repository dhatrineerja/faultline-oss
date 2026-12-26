"""What changed in a tracked package since the last build, for alerts.

Each site build compares today's facts with the ones saved at the build before it. Only changes a
person would act on are recorded, and only facts: no score movements, because a score can move when
other packages do. The first build only saves the facts, so nothing old is reported as news.

  site/facts.csv     the facts at the last build
  site/changes.csv   every change found, with the day it was seen

From these the site gets changes.csv and one Atom feed per package, which anyone can follow in a
feed reader without an account.
"""

import csv
import re
from datetime import UTC, date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

SITE = "https://faultline-umber.vercel.app"
FACTS_REL = "site/facts.csv"
CHANGES_REL = "site/changes.csv"
FACTS = ["package", "archived", "inactive", "advisories", "release_days"]
CHANGES = ["seen_on", "package", "kind"]
SILENT_DAYS = 365  # a release after at least this long is news
FEED_ENTRIES = 50
TEXT = {
    "archived": "was archived on GitHub",
    "unarchived": "is no longer archived on GitHub",
    "inactive": "is no longer marked active on PyPI",
    "active": "is marked active on PyPI again",
    "advisory": "has an unfixed security advisory on its newest release",
    "advisory_fixed": "no longer has an unfixed advisory on its newest release",
    "released_again": "released again after a year or more without a release",
}


def compare(before: dict, after: dict) -> list[str]:
    """The kinds of change between two sets of facts. An unknown value is never a change."""

    def became(key: str) -> bool | None:
        old, new = before[key], after[key]
        return None if old == "" or new == "" or old == new else new == "true"

    out = []
    for key, on, off in (
        ("archived", "archived", "unarchived"),
        ("inactive", "inactive", "active"),
    ):
        changed = became(key)
        if changed is not None:
            out.append(on if changed else off)
    if before["advisories"] != "" and after["advisories"] != "":
        old, new = int(before["advisories"]), int(after["advisories"])
        if new and not old:
            out.append("advisory")
        elif old and not new:
            out.append("advisory_fixed")
    if before["release_days"] != "" and after["release_days"] != "":
        old, new = int(before["release_days"]), int(after["release_days"])
        if old >= SILENT_DAYS and new < old:
            out.append("released_again")
    return out


def find(before: list[dict], after: list[dict], today: date) -> list[dict]:
    known = {r["package"]: r for r in before}
    return [
        {"seen_on": str(today), "package": r["package"], "kind": kind}
        for r in after
        if r["package"] in known
        for kind in compare(known[r["package"]], r)
    ]


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def facts(con) -> list[dict]:
    """Today's facts from the health_score table, as the text they are saved as. Every package is
    included, also one without a known repository: its page links to its feed."""
    rows = con.execute(
        "select package, is_archived, is_inactive, open_advisories, release_recency_days "
        "from health_score order by package"
    ).fetchall()

    def text(value) -> str:
        return "" if value is None else str(value).lower()

    return [dict(zip(FACTS, map(text, r), strict=True)) for r in rows]


def slug(package: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "-", package)


def feed(title: str, link: str, own: str, rows: list[dict], updated: str) -> str:
    """An Atom feed. An entry's id never changes, so a reader shows each change once."""
    entries = "".join(
        f"""
  <entry>
    <id>tag:faultline-umber.vercel.app,{r["seen_on"]}:{escape(r["package"])}/{r["kind"]}</id>
    <title>{escape(r["package"])} {TEXT[r["kind"]]}</title>
    <updated>{r["seen_on"]}T00:00:00Z</updated>
    <link href="{SITE}/packages/{slug(r["package"])}/"/>
    <summary>Seen by Faultline on {r["seen_on"]}. A reason to look, not proof that something is wrong.</summary>
  </entry>"""
        for r in sorted(rows, key=lambda r: r["seen_on"], reverse=True)[:FEED_ENTRIES]
    )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <id>{SITE}{own}</id>
  <title>{escape(title)}</title>
  <updated>{updated}</updated>
  <link href="{link}"/>
  <link rel="self" href="{SITE}{own}"/>
  <author><name>Faultline</name></author>{entries}
</feed>
"""


def write_feeds(packages: list[str], rows: list[dict], folder: Path, start: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    by_package: dict[str, list[dict]] = {}
    for r in rows:
        by_package.setdefault(r["package"], []).append(r)

    def updated(some: list[dict]) -> str:
        return max((r["seen_on"] for r in some), default=start) + "T00:00:00Z"

    for name in packages:
        mine = by_package.get(name, [])
        own = f"/feeds/{slug(name)}.xml"
        text = feed(f"{name}: changes", f"{SITE}/packages/{slug(name)}/", own, mine, updated(mine))
        (folder / f"{slug(name)}.xml").write_text(text, encoding="utf-8", newline="\n")
    text = feed(
        "Faultline: all changes", f"{SITE}/trends/", "/all-changes.xml", rows, updated(rows)
    )
    (folder.parent / "all-changes.xml").write_text(text, encoding="utf-8", newline="\n")


def update(con, lake: Path, out: Path, static: Path, sync: bool, upload: bool) -> int:
    """Find today's changes, save them, and write what the site needs. Returns how many are new."""
    if sync:
        from faultline.lake.store import fetch

        fetch(FACTS_REL, lake)
        fetch(CHANGES_REL, lake)
    today = datetime.now(UTC).date()
    before, after = read(lake / FACTS_REL), facts(con)
    old = read(lake / CHANGES_REL)
    # a change that comes and goes within a day is reported once
    seen = {tuple(r[c] for c in CHANGES) for r in old}
    new = [r for r in find(before, after, today) if tuple(r[c] for c in CHANGES) not in seen]
    write(lake / CHANGES_REL, CHANGES, old + new)
    write(lake / FACTS_REL, FACTS, after)
    write(
        out / "changes.csv",
        [*CHANGES, "text"],
        [{**r, "text": TEXT[r["kind"]]} for r in old + new]
        # Evidence cannot read a file without rows; the pages leave this one out
        or [{"seen_on": str(today), "package": "", "kind": "", "text": ""}],
    )
    write_feeds([r["package"] for r in after], old + new, static / "feeds", "2026-12-26")
    if upload:
        from faultline.lake.store import upload_batch

        files = [(lake / rel, rel) for rel in (CHANGES_REL, FACTS_REL)]
        upload_batch(files, f"Changes: {len(new)} new")
    return len(new)
