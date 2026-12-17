"""Release history for the backtest, as complete as it can be made.

PyPI's own JSON API is the main source. ClickHouse's copy of the release table is missing versions
(the newest release of about 1 in 8 packages, measured on 17 December 2026), so it is used only to
add what PyPI no longer has: packages and versions that have since been deleted.
"""

import json
from concurrent.futures import ThreadPoolExecutor

import httpx

from faultline.evaluation.clickhouse import query
from faultline.evaluation.lists import CACHE

INACTIVE = "Development Status :: 7 - Inactive"
RELEASES = CACHE / "releases-full.json"
VERSIONS = CACHE / "version-meta.json"
WORKERS = 8


def _get_json(client: httpx.Client, url: str) -> dict | None:
    """The document, or None for a 404. Anything else is retried and then raised."""
    last: Exception | None = None
    for _ in range(4):
        try:
            resp = client.get(url)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            last = exc
    raise RuntimeError(f"{url} kept failing: {last}")


def merge(pypi_doc: dict | None, mirror: list[list]) -> list[list]:
    """[[version, ISO upload time, yanked], ...] sorted by time. PyPI wins where both have it."""
    out = {version: [version, at, False] for version, at in mirror}
    for version, files in ((pypi_doc or {}).get("releases") or {}).items():
        times = [f["upload_time"] for f in files if f.get("upload_time")]
        if times:
            out[version] = [version, min(times), all(f.get("yanked") for f in files)]
    return sorted(out.values(), key=lambda r: (r[1], r[0]))


def load_releases(names: list[str]) -> dict[str, list[list]]:
    cache = json.loads(RELEASES.read_text(encoding="utf-8")) if RELEASES.exists() else {}
    missing = sorted(set(names) - set(cache))
    if not missing:
        return cache
    mirror: dict[str, list] = {}
    with httpx.Client(timeout=180, follow_redirects=True) as client:
        for at in range(0, len(missing), 250):
            quoted = ",".join(f"'{n}'" for n in missing[at : at + 250])
            rows = query(
                client,
                "SELECT key, groupArray(tuple(version, at)) AS releases FROM ("
                "SELECT replaceRegexpAll(lower(name), '[-_.]+', '-') AS key, version, "
                "formatDateTime(min(upload_time), '%Y-%m-%dT%H:%i:%S') AS at "
                f"FROM pypi.projects WHERE key IN ({quoted}) GROUP BY key, version) GROUP BY key",
            )
            mirror.update({r["key"]: r["releases"] for r in rows})

        def one(name: str) -> tuple[str, list[list]]:
            doc = _get_json(client, f"https://pypi.org/pypi/{name}/json")
            return name, merge(doc, mirror.get(name, []))

        with ThreadPoolExecutor(WORKERS) as pool:
            cache.update(pool.map(one, missing))
    RELEASES.write_text(json.dumps(cache), encoding="utf-8")
    return cache


def newest_before(releases: list[list], day: str) -> str | None:
    """The newest version published before the ISO date, preferring ones that are not yanked."""
    before = [r for r in releases if r[1] < day]
    kept = [r for r in before if not r[2]] or before
    return max(kept, key=lambda r: r[1])[0] if kept else None


def version_meta(pairs: set[tuple[str, str]]) -> dict[str, dict]:
    """Inactive flag and requirements of specific releases, keyed "name==version"."""
    cache = json.loads(VERSIONS.read_text(encoding="utf-8")) if VERSIONS.exists() else {}
    missing = sorted(p for p in pairs if f"{p[0]}=={p[1]}" not in cache)
    if not missing:
        return cache
    with httpx.Client(timeout=60, follow_redirects=True) as client:

        def one(pair: tuple[str, str]) -> tuple[str, dict | None]:
            name, version = pair
            doc = _get_json(client, f"https://pypi.org/pypi/{name}/{version}/json")
            if doc is None:
                return f"{name}=={version}", None
            info = doc["info"]
            return f"{name}=={version}", {
                "inactive": INACTIVE in (info.get("classifiers") or []),
                "requires": info.get("requires_dist") or [],
            }

        with ThreadPoolExecutor(WORKERS) as pool:
            found = dict(pool.map(one, missing))
        gone = [k for k, v in found.items() if v is None]
        for key in gone:  # deleted from PyPI since: take what the mirror has
            name, version = key.split("==", 1)
            rows = query(
                client,
                f"SELECT max(has(classifiers, '{INACTIVE}')) AS inactive, "
                "argMax(requires_dist, length(requires_dist)) AS requires FROM pypi.projects "
                "WHERE replaceRegexpAll(lower(name), '[-_.]+', '-') = {} AND version = {}".format(
                    "'" + name.replace("'", "") + "'", "'" + version.replace("'", "") + "'"
                ),
            )
            row = rows[0] if rows else {}
            found[key] = {
                "inactive": bool(row.get("inactive")),
                "requires": row.get("requires") or [],
            }
    cache.update(found)
    VERSIONS.write_text(json.dumps(cache), encoding="utf-8")
    return cache
