#!/usr/bin/env python3
"""graphify-extract-gate — block a /graphify --update merge when a re-extracted
file came back with far fewer nodes than it had before.

Handing a whole large file to one extraction subagent collapses it: a 3,000-line
reflections.md went 192 → 48 nodes, a 300-line dreams.md 50 → 17. graphify's
replace-on-re-extract deletes the old nodes first, so once merged they are gone.

Run it from the workspace root during `/graphify memory --update`, after the
new extraction is written to graphify-out/.graphify_semantic_new.json and before
it is saved to the cache or merged (graphify-out/.graphify_uncached.txt still
exists at that point):

    "$(cat graphify-out/.graphify_python)" scripts/graphify-extract-gate.py

exit 0 = every file passed; exit 1 = some files fell below the ratio — re-extract
those in slices (split at `## ` headings) and run the gate again. Read-only.

Nothing runs this automatically: the graphify flags only remind the agent. For
a reliable check, add it to your installed graphify SKILL.md before the
cache-save step.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

OUT = Path("graphify-out")


def _norm(path: str, root: str) -> str:
    """graph.json stores paths relative to the scan root, subagents emit absolute ones."""
    p = path.replace("\\", "/")
    prefix = root.rstrip("/") + "/"
    return p[len(prefix):] if p.startswith(prefix) else p


def counts(nodes: list[dict], root: str) -> Counter:
    """Distinct node ids per file (adjacent slices may each emit the same id)."""
    return Counter(src for src, _ in {(_norm(n.get("source_file") or "", root), n.get("id")) for n in nodes})


def check(old: Counter, new: Counter, files: list[str], ratio: float, min_old: int) -> list[tuple[str, int, int]]:
    """(file, old, new) for files below the ratio. New files and tiny ones are not judged."""
    return [(f, old[f], new[f]) for f in files if old[f] >= min_old and new[f] < old[f] * ratio]


def main() -> int:
    ap = argparse.ArgumentParser(description="Compare old vs new node counts of re-extracted files before merging (read-only)")
    ap.add_argument("--old", type=Path, default=OUT / "graph.json", help="current graph")
    ap.add_argument("--new", type=Path, default=OUT / ".graphify_semantic_new.json",
                    help="this run's fresh extraction (cache hits excluded)")
    ap.add_argument("--files", type=Path, default=OUT / ".graphify_uncached.txt",
                    help="files re-extracted this run, one per line; missing from --new = 0 nodes")
    ap.add_argument("--ratio", type=float, default=0.7, help="block below this share of the old count (default 0.7)")
    ap.add_argument("--min-old", type=int, default=5, help="skip files that had fewer old nodes (default 5)")
    args = ap.parse_args()

    root = (OUT / ".graphify_root").read_text(encoding="utf-8").strip()
    old = counts(json.loads(args.old.read_text(encoding="utf-8"))["nodes"], root)
    new = counts(json.loads(args.new.read_text(encoding="utf-8"))["nodes"], root)
    files = [_norm(f, root) for f in args.files.read_text(encoding="utf-8").splitlines() if f.strip()]

    bad = check(old, new, files, args.ratio, args.min_old)
    for f in files:
        mark = "x" if any(b[0] == f for b in bad) else " "
        print(f"{mark} {f}: {old[f]} -> {new[f]}")
    if bad:
        print(f"\n{len(bad)} file(s) below {args.ratio:.0%} of their old node count: re-extract them in "
              "slices (split at `## ` headings). Do not merge, and do not force past graphify's shrink guard.",
              file=sys.stderr)
        return 1
    print(f"\n{len(files)} file(s) passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
