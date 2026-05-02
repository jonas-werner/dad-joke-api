"""
Parse candidate jokes out of a cached Reddit thread page (text/markdown) and
emit a JSON list with content-hash IDs for human curation.

This is a *helper* for refreshing/expanding the curated joke list. The actual
src/jokes.json is hand-curated from the parsed candidates produced by this
script -- we lightly rephrase entries, dedupe across threads, and discard any
that aren't great. We don't claim ownership of the underlying gags; see
ATTRIBUTION in the API landing page.

Why not fetch live? Reddit started enforcing OAuth on its public endpoints in
2023; unauthenticated requests now return HTTP 403. To refresh:

  1. In your browser (or with an OAuth-equipped tool), download the post page
     at e.g. https://old.reddit.com/r/dadjokes/comments/<id>/.../ as text.
  2. Save it to scripts/cache/<id>.txt
  3. Run:  .venv/bin/python scripts/build_jokes.py scripts/cache/<id>.txt

Usage:
    build_jokes.py <input-text-file> [--out PATH] [--source-url URL]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

MIN_JOKE_LEN = 12
LONG_JOKE_LEN = 600

# Lines that match these patterns are reddit chrome / boilerplate and should
# be skipped during candidate extraction.
BOILERPLATE_PATTERNS = [
    re.compile(r"^\[.*\]\(https?://"),  # markdown link-only lines
    re.compile(r"^\s*-\s*apps\s*&\s*tools", re.I),
    re.compile(r"^submitted .* ago by", re.I),
    re.compile(r"^all \d+ comments", re.I),
    re.compile(r"^sorted by:", re.I),
    re.compile(r"^use the following search parameters", re.I),
    re.compile(r"^\d{1,5}\s*$"),  # bare karma counts
    re.compile(r"^# ", re.I),  # markdown headings
    re.compile(r"^limit my search to", re.I),
    re.compile(r"^© \d{4} reddit", re.I),
    re.compile(r"^reddit and the alien logo", re.I),
    re.compile(r"^use of this site constitutes", re.I),
    re.compile(r"^π Rendered by PID", re.I),
    re.compile(r"^Reddit uses cookies", re.I),
    re.compile(r"^MODERATORS$", re.I),
    re.compile(r"^a community for", re.I),
    re.compile(r"^see the search faq", re.I),
    re.compile(r"^advanced search:", re.I),
    re.compile(r"^shortlink:", re.I),
    re.compile(r"^subreddit:subreddit", re.I),
    re.compile(r"^e\.g\.`subreddit:", re.I),
]


def normalize_for_hash(joke: str) -> str:
    s = joke.lower()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def joke_id(joke: str) -> str:
    return hashlib.sha256(normalize_for_hash(joke).encode("utf-8")).hexdigest()[:8]


def is_boilerplate(line: str) -> bool:
    return any(p.search(line) for p in BOILERPLATE_PATTERNS)


def extract_candidates(text: str) -> list[str]:
    """Pull candidate joke strings from a markdown/text dump of a Reddit thread.

    Heuristic: split on blank lines, drop boilerplate, drop too-short lines,
    collapse internal whitespace. Returns ordered, not yet deduped.
    """
    chunks = re.split(r"\n\s*\n", text)
    out: list[str] = []
    for chunk in chunks:
        line = chunk.strip()
        if not line:
            continue
        if is_boilerplate(line):
            continue
        line = re.sub(r"^[\*\-\u2022>#]+\s*", "", line)
        line = re.sub(r"\s+", " ", line)
        if len(line) < MIN_JOKE_LEN:
            continue
        out.append(line)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="path to cached source text file")
    parser.add_argument("--out", default="-", help="output path or '-' for stdout (default: stdout)")
    parser.add_argument("--source-url", default="", help="record the source URL in output metadata")
    args = parser.parse_args()

    text = Path(args.input).read_text(encoding="utf-8")
    candidates = extract_candidates(text)

    # Dedupe within this file by content hash.
    seen: dict[str, dict] = {}
    for c in candidates:
        jid = joke_id(c)
        if jid in seen:
            continue
        seen[jid] = {"id": jid, "joke": c, "len": len(c), "long": len(c) > LONG_JOKE_LEN}

    payload = {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_url": args.source_url,
        "input_file": args.input,
        "stats": {"total_unique": len(seen)},
        "candidates": sorted(seen.values(), key=lambda x: x["id"]),
    }

    out = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.out == "-":
        sys.stdout.write(out + "\n")
    else:
        Path(args.out).write_text(out + "\n", encoding="utf-8")
        print(f"wrote {len(seen)} unique candidates to {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
