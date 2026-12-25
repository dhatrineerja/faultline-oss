"""Faultline dependency check, for GitHub Actions or the command line.

Reads the dependency files in a repository (requirements*.txt, pyproject.toml, uv.lock,
poetry.lock), looks each package up in the published Faultline scores, and writes a short report in
Markdown. With --base it reports only the packages added since that git ref, which is what a pull
request comment should say.

It needs only Python 3.11+. Nothing from your repository is sent anywhere: the one network request
downloads the public scores file. Faultline covers the 2,000 most downloaded Python packages, and
the report says how many of yours that was.

Wording note: a low score means low recent maintenance activity. It is a reason to look, not a
verdict, and it says nothing about the people who maintain a package.
"""

import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import tomllib
import urllib.request
from pathlib import Path, PurePosixPath

DATA_URL = "https://huggingface.co/datasets/dhatrineerja/faultline-scores/resolve/main/scores.csv"
SITE = "https://faultline-umber.vercel.app"
SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "site-packages",
    "build",
    "dist",
    ".tox",
}
FILES = ("pyproject.toml", "uv.lock", "poetry.lock")
MARK = "<!-- faultline-findings: "
CATEGORIES = ("archived", "inactive", "advisory", "low-activity")

NAME = r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?"
REQUIREMENT = re.compile(rf"^({NAME})\s*(?:\[[^\]]*\])?\s*(.*)$")


def key(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


def requirement(text: str) -> str | None:
    m = REQUIREMENT.match(text.strip())
    if not m or (m.group(2) and not re.match(r"[<>=!~;@(,]", m.group(2))):
        return None
    return m.group(1)


def from_requirements(text: str) -> set[str]:
    found = set()
    for line in text.splitlines():
        line = re.sub(r"(^|\s)#.*$", "", line).strip()
        if not line or line.startswith("-") or re.match(r"^[a-z+]+://", line, re.IGNORECASE):
            continue
        name = requirement(line)
        if name:
            found.add(key(name))
    return found


def from_pyproject(text: str) -> set[str]:
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return set()
    found = set()
    for item in (doc.get("project") or {}).get("dependencies") or []:
        name = requirement(item)
        if name:
            found.add(key(name))
    # optional dependency groups (extras) and PEP 735 dependency groups: development tools count too
    groups = list(((doc.get("project") or {}).get("optional-dependencies") or {}).values())
    groups += list((doc.get("dependency-groups") or {}).values())
    for group in groups:
        for item in group:
            name = requirement(item) if isinstance(item, str) else None
            if name:
                found.add(key(name))
    poetry = (doc.get("tool") or {}).get("poetry") or {}
    tables = [poetry.get("dependencies") or {}]
    tables += [g.get("dependencies") or {} for g in (poetry.get("group") or {}).values()]
    for table in tables:
        found |= {key(n) for n in table if key(n) != "python"}
    return found


def from_lock(text: str) -> set[str]:
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return set()
    found = set()
    for package in doc.get("package") or []:
        source = package.get("source") or {}
        if any(k in source for k in ("editable", "virtual", "directory")):
            continue  # the project itself or a local workspace member
        if package.get("name"):
            found.add(key(package["name"]))
    return found


def parse(filename: str, text: str) -> set[str]:
    base = PurePosixPath(filename).name.lower()
    if base in ("uv.lock", "poetry.lock"):
        return from_lock(text)
    if base == "pyproject.toml":
        return from_pyproject(text)
    return from_requirements(text)


def is_dependency_file(name: str) -> bool:
    return name in FILES or bool(re.fullmatch(r"requirements.*\.txt", name))


def find_files(root: Path) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if path.is_file() and is_dependency_file(path.name):
            out.append(rel)
    return out


def read_head(root: Path, rel: Path) -> str:
    return (root / rel).read_text(encoding="utf-8", errors="replace")


def read_base(root: Path, base: str, rel: Path) -> str:
    result = subprocess.run(
        ["git", "show", f"{base}:{rel.as_posix()}"],
        check=False,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.stdout if result.returncode == 0 else ""


def load_scores(source: str) -> dict[str, dict]:
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=60) as response:
            text = response.read().decode("utf-8")
    else:
        text = Path(source).read_text(encoding="utf-8")
    return {key(r["package"]): r for r in csv.DictReader(io.StringIO(text))}


def findings(row: dict) -> list[tuple[str, str]]:
    """(category, text) for each reason to look at a package. Same rules as the site."""
    out = []
    yes = lambda v: str(v).lower() == "true"
    if yes(row.get("is_archived")):
        out.append(("archived", "archived on GitHub"))
    if yes(row.get("is_inactive")):
        out.append(("inactive", "not active on PyPI"))
    if float(row.get("open_advisories") or 0) > 0:
        out.append(("advisory", "unfixed security advisory on its newest release"))
    if not yes(row.get("possibly_stable")):
        score = row.get("score")
        days = row.get("release_recency_days")
        if score not in (None, "") and float(score) < 35:
            out.append(("low-activity", "low maintenance activity"))
        if days not in (None, "") and float(days) > 730:
            out.append(("low-activity", "no release in 2 years"))
        if row.get("status") == "dormant":
            out.append(("low-activity", "no merge or release in 90 days"))
    return out


def scan(projects: dict[str, set[str]], scores: dict[str, dict]) -> dict:
    """projects: {name: package keys}. Returns what the report needs."""
    used: dict[str, list[str]] = {}
    for project, names in projects.items():
        for name in names:
            used.setdefault(name, []).append(project)
    tracked = []
    for name, repos in used.items():
        row = scores.get(name)
        if row:
            tracked.append({"row": row, "projects": repos, "findings": findings(row)})
    tracked.sort(key=lambda t: (-len(t["findings"]) * len(t["projects"]), t["row"]["package"]))
    return {
        "total": len(used),
        "tracked": len(tracked),
        "worth": [t for t in tracked if t["findings"]],
        "untracked": sorted(set(used) - {key(t["row"]["package"]) for t in tracked}),
    }


def markdown(result: dict, as_of: str, heading: str) -> str:
    if not result["total"]:
        return ""
    lines = [f"## {heading}", ""]
    if not result["worth"]:
        lines.append(
            f"Nothing stood out among the {result['tracked']} of {result['total']} packages "
            f"that Faultline tracks (scores as of {as_of})."
        )
    else:
        lines.append(
            f"{len(result['worth'])} of {result['tracked']} tracked packages are worth a look "
            f"(scores as of {as_of}):"
        )
        lines.append("")
        for t in result["worth"][:25]:
            name = t["row"]["package"]
            where = (
                f" in {', '.join(t['projects'])}"
                if len(t["projects"]) > 1 or t["projects"] != ["."]
                else ""
            )
            score = t["row"].get("score") or "no score"
            reasons = "; ".join(text for _, text in t["findings"])
            lines.append(f"- [`{name}`]({SITE}/packages/{name}/) (score {score}){where}: {reasons}")
        if len(result["worth"]) > 25:
            lines.append(f"- and {len(result['worth']) - 25} more")
    unchecked = result["total"] - result["tracked"]
    lines.append("")
    lines.append(
        f"Faultline tracks the 2,000 most downloaded Python packages, so {unchecked} of the "
        f"{result['total']} packages here were not checked. A low score means low recent "
        "maintenance activity: a reason to look, not proof something is wrong. "
        f"[How the score works]({SITE}/about/)"
    )
    # not shown on GitHub; lets the next run tell what is new, even past the 25 listed above
    flagged = {t["row"]["package"]: [text for _, text in t["findings"]] for t in result["worth"]}
    lines += ["", f"{MARK}{json.dumps(flagged)} -->"]
    return "\n".join(lines) + "\n"


def flagged_in(report: str) -> dict[str, list[str]] | None:
    """The packages and findings of an earlier report, or None if it does not carry them."""
    m = re.search(re.escape(MARK) + r"(\{.*\}) -->", report)
    try:
        return json.loads(m.group(1)) if m else None
    except ValueError:
        return None


def news(before: str, after: str) -> str:
    """What to say about the difference between two reports; empty when nothing new was found.
    Scores move every day, so only findings count."""
    old, new = flagged_in(before), flagged_in(after)
    if old is None or new is None:
        return ""
    lines = []
    for name, reasons in new.items():
        added = [r for r in reasons if r not in old.get(name, [])]
        if added:
            lines.append(f"- [`{name}`]({SITE}/packages/{name}/): {'; '.join(added)}")
    if not lines:
        return ""
    more = [f"- and {len(lines) - 25} more"] if len(lines) > 25 else []
    return "\n".join(["New since the last check:", "", *lines[:25], *more]) + "\n"


def chat_message(result: dict, as_of: str, label: str = "") -> str:
    """A short plain-text message for chat tools. Empty when nothing is worth a look."""
    if not result["worth"]:
        return ""
    head = f"Faultline{' (' + label + ')' if label else ''}: {len(result['worth'])} of {result['tracked']} tracked packages are worth a look (scores as of {as_of})."
    lines = [head]
    for t in result["worth"][:10]:
        name = t["row"]["package"]
        reasons = "; ".join(text for _, text in t["findings"])
        lines.append(f"- {name} ({SITE}/packages/{name}/): {reasons}")
    if len(result["worth"]) > 10:
        lines.append(f"- and {len(result['worth']) - 10} more")
    lines.append("A reason to look, not proof something is wrong.")
    return "\n".join(lines)


def post_webhook(url: str, message: str) -> bool:
    """POST the message as JSON. `text` is read by Slack and Mattermost, `content` by Discord.
    The URL is a secret: it is never printed."""
    if not url.startswith("https://"):
        print("Webhook skipped: the URL must start with https://", file=sys.stderr)
        return False
    body = json.dumps({"text": message, "content": message[:1900]}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20):
            return True
    except (OSError, ValueError) as exc:  # a failed chat message must not fail the build
        print(f"Webhook failed: {type(exc).__name__}", file=sys.stderr)
        return False


def collect(root: Path, base: str | None) -> dict[str, set[str]]:
    """Packages per project folder. With `base`, only those not present in that git ref."""
    projects: dict[str, set[str]] = {}
    for rel in find_files(root):
        names = parse(rel.name, read_head(root, rel))
        if base:
            names -= parse(rel.name, read_base(root, base, rel))
        folder = rel.parent.as_posix()
        projects.setdefault(folder, set()).update(names)
    return {k: v for k, v in projects.items() if v}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--root", default=".", type=Path)
    ap.add_argument(
        "--base", help="only report packages added since this git ref (for pull requests)"
    )
    ap.add_argument("--data", default=DATA_URL, help="URL or path of scores.csv")
    ap.add_argument("--out", type=Path, help="write the Markdown report here")
    ap.add_argument(
        "--fail-on", default="", help=f"comma list of {', '.join(CATEGORIES)}; exit 1 on any"
    )
    ap.add_argument(
        "--webhook-env",
        default="",
        help="name of an environment variable that holds a chat webhook URL (Slack, Discord)",
    )
    ap.add_argument(
        "--compare",
        nargs=2,
        type=Path,
        metavar=("OLD", "NEW"),
        help="only print what the second report has that the first did not",
    )
    args = ap.parse_args()
    if args.compare:
        print(news(*(p.read_text(encoding="utf-8") for p in args.compare)), end="")
        return 0

    bad = set(filter(None, (c.strip() for c in args.fail_on.split(",")))) - set(CATEGORIES)
    if bad:
        print(f"unknown --fail-on value: {', '.join(sorted(bad))}", file=sys.stderr)
        return 2
    projects = collect(args.root.resolve(), args.base)
    scores = load_scores(args.data)
    as_of = max((r.get("as_of", "") for r in scores.values()), default="")
    result = scan(projects, scores)
    heading = (
        "Faultline: packages added in this pull request"
        if args.base
        else "Faultline dependency check"
    )
    text = markdown(result, as_of, heading)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text or "No dependencies found.")
    if args.webhook_env and os.environ.get(args.webhook_env):
        message = chat_message(result, as_of, os.environ.get("GITHUB_REPOSITORY", ""))
        if message and post_webhook(os.environ[args.webhook_env], message):
            print("Sent a chat message.")
    wanted = {c.strip() for c in args.fail_on.split(",") if c.strip()}
    hit = [t for t in result["worth"] if wanted & {c for c, _ in t["findings"]}]
    if hit:
        print(
            f"::error::Faultline: {len(hit)} package(s) match --fail-on={args.fail_on}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
