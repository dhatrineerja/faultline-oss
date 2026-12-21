"""Search catalogue, similar packages and licence flags for the site.

Everything here is derived from what packages say about themselves on PyPI (description, keywords,
licence) plus the dependency trees. Similar packages are nearest neighbours of the description and
keywords under a small open embedding model, computed at build time; no service is called.
"""

import re

MODEL = "BAAI/bge-small-en-v1.5"
MIN_SIMILARITY = 0.75
NEIGHBOURS = 5


def same_family(a: str, b: str) -> bool:
    """pytest and pytest-mock, requests and requests-futures: an add-on, not an alternative."""
    x, y = (set(re.split(r"[-_.]+", n.lower())) for n in (a, b))
    return x <= y or y <= x


def embed(texts: list[str]):
    from fastembed import TextEmbedding

    return list(TextEmbedding(MODEL).embed(texts))


def search_text(package: str, summary: str, keywords: str) -> str:
    """What each package is embedded as for meaning-based search. The browser must match it."""
    return f"{package}: {summary or ''} {keywords or ''}".strip()


def quantise(vectors) -> bytes:
    """Unit-length vectors as signed bytes (value x 127): a quarter of the size, same ranking."""
    import numpy as np

    v = np.asarray(vectors, dtype=float)
    v = v / np.linalg.norm(v, axis=1, keepdims=True)
    return np.round(v * 127).astype(np.int8).tobytes()


def similar(names: list[str], vectors) -> list[tuple[str, str, float]]:
    """(package, similar package, cosine similarity), the closest few per package."""
    import numpy as np

    v = np.asarray(vectors, dtype=float)
    v = v / np.linalg.norm(v, axis=1, keepdims=True)
    scores = v @ v.T
    out = []
    for i, name in enumerate(names):
        found = 0
        for j in np.argsort(-scores[i], kind="stable"):
            if found == NEIGHBOURS or scores[i, j] < MIN_SIMILARITY:
                break
            if j == i or same_family(name, names[j]):
                continue
            out.append((name, names[j], round(float(scores[i, j]), 3)))
            found += 1
    return out


def _alternatives(licence: str) -> list[str]:
    """The licences a user may choose between. PyPI classifiers are joined with ';'."""
    return [p for p in re.split(r"\s+OR\s+|;", licence or "", flags=re.IGNORECASE) if p.strip()]


def _copyleft(part: str) -> bool:
    p = part.lower()
    if "lesser" in p or "lgpl" in p or "exception" in p:
        return False
    return "gpl" in p or "general public license" in p


def strong_copyleft(licence: str) -> bool:
    """True when every licence on offer is GPL or AGPL (LGPL and linking exceptions are not)."""
    parts = _alternatives(licence)
    return bool(parts) and all(_copyleft(p) for p in parts)


def permissive(licence: str) -> bool:
    """True when at least one licence on offer is a common permissive one."""
    pattern = r"\b(mit|bsd|apache|isc|psf|python software foundation|unlicense|zlib)\b"
    return any(re.search(pattern, p.lower()) for p in _alternatives(licence))
