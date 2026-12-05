#!/usr/bin/env python3
"""Print the next PyPI version for tryorchard-cli: the highest published X.Y.Z with
its patch bumped by one (e.g. 0.0.4 -> 0.0.5). The release workflow stamps this into
pyproject.toml before building, so every merge to main ships a fresh, non-colliding
version with no manual bump. A 404 (package not yet on PyPI) starts the series at
0.0.1; any other fetch failure is raised so a release never ships a stale version.

The release job serializes runs (concurrency group), so each run sees the previous
run's publish before computing the next number — no two runs pick the same version.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

NAME = "tryorchard-cli"


def next_version() -> str:
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{NAME}/json", timeout=15) as r:
            releases = list(json.load(r).get("releases", {}))
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        releases = []  # not on PyPI yet -> start at 0.0.1
    triples = [
        tuple(int(p) for p in v.split("."))
        for v in releases
        if v.count(".") == 2 and all(p.isdigit() for p in v.split("."))
    ]
    major, minor, patch = max(triples, default=(0, 0, 0))
    return f"{major}.{minor}.{patch + 1}"


if __name__ == "__main__":
    print(next_version())
