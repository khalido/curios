"""Build pipeline for the flat content datasets — everything except the clock.

tv / movie / book quotes, puzzles, facts, and ideas all share a shape: a flat list of
entries, hand-curated or scraped into JSONL snapshots under `sources/<type>/`.
This module reads every `*.jsonl` snapshot for a type, validates, dedups,
sorts, and writes the type's `dist/` file as a flat array.

Entries are flat — no `{meta, payload}` envelope. Every type shares the fields
`source`, `rating`, `lang` at the top level; the rest are type-specific. Flat
keeps the data trivial to parse on constrained consumers (Pi Pico etc.).

There is no fetch step — scrapers (`src/fetch_*.py`) produce the
snapshots out of band; the build only reads them.

Run via the `build.py` runner, or stand-alone:
    uv run python src/flat.py tv        # build one type
    uv run python src/flat.py --verify tv
"""

import json
import sys
from collections import defaultdict

from common import (
    DIFFICULTIES,
    DIFFICULTY_ORDER,
    DIST_DIR,
    RATINGS,
    SOURCES_DIR,
    clean_text,
    normalize_for_key,
    write_json,
)

# The six canonical puzzle categories. The finer label lives in `tags`. Kept
# here (not common.py) because it's per-type config, like the rest of TYPES.
PUZZLE_CATEGORIES = ["logic", "math", "science", "spatial", "riddle", "wordplay"]

# Canonical fact categories — one pool across ten topics for daily briefs.
FACT_CATEGORIES = [
    "space",
    "animals",
    "ocean",
    "body",
    "science",
    "inventions",
    "history",
    "words",
    "australia",
    "ai",
]

# Canonical idea domains — math as the anchor, plus cross-pollinating fields.
IDEA_CATEGORIES = ["math", "physics", "computing", "systems", "biology", "economics"]

EXPLAINER_TYPES = {"interactive", "video", "article"}


def _order_counts(counts: dict, order: list) -> dict:
    """Order a breakdown dict by a canonical sequence (e.g. easy<medium<hard),
    with any unlisted keys sorted alphabetically after the known ones."""
    rank = {k: i for i, k in enumerate(order)}
    keys = sorted(counts, key=lambda k: (rank.get(k, len(order)), k))
    return {k: counts[k] for k in keys}

# Per-type config:
#   text     — the entry's primary text field (cleaned, and used for dedup).
#   output   — the dist/ filename. Quote types keep a `-quotes` suffix; puzzles
#              and facts aren't quotes, so they get their own name.
#   required — fields every entry must carry. `source` and `rating` are
#              required for every type; `lang` defaults to "en" if absent.
#   sort     — key tuple for deterministic output ordering.
# Any field beyond `required` passes through untouched, so per-type extras
# (episode, year, answer, image, tags) need no code change here.
TYPES = {
    "tv": {
        "text": "quote",
        "output": "tv-quotes.json",
        "required": ["quote", "speaker", "show", "rating", "source"],
        "sort": ("show", "episode", "speaker", "quote"),
    },
    "movie": {
        "text": "quote",
        "output": "movie-quotes.json",
        "required": ["quote", "speaker", "movie", "rating", "source"],
        "sort": ("movie", "speaker", "quote"),
    },
    "book": {
        "text": "quote",
        "output": "book-quotes.json",
        "required": ["quote", "author", "title", "rating", "source"],
        "sort": ("author", "title", "quote"),
    },
    "comic": {
        "text": "quote",
        "output": "comic-quotes.json",
        # `speaker` is optional — many comic entries are multi-speaker
        # exchanges, with the speaker labels inline in the quote text.
        "required": ["quote", "comic", "rating", "source"],
        "sort": ("comic", "quote"),
    },
    "puzzle": {
        "text": "question",
        "output": "puzzles.json",
        # `answer` is intentionally optional — a consumer can show the question
        # and reveal the answer separately, and some puzzles are open-ended.
        # `category` is one of six canonical buckets (logic, math, science,
        # spatial, riddle, wordplay); finer labels go in the optional `tags`.
        # `difficulty` (easy/medium/hard) is orthogonal to `rating`.
        # `max_length` is a generous sanity cap — great puzzles can be long,
        # and tight-layout consumers (e.g. 80 mm thermal receipts) filter by
        # `receipt_limit` (320 chars) themselves.
        "required": ["question", "category", "difficulty", "rating", "source", "source_url"],
        "categories": PUZZLE_CATEGORIES,
        "max_length": 600,
        "receipt_limit": 320,
        "sort": ("category", "difficulty", "question"),
    },
    "fact": {
        "text": "fact",
        "output": "facts.json",
        "required": ["fact", "category", "rating", "source", "source_url"],
        "categories": FACT_CATEGORIES,
        "max_length": 200,
        "receipt_limit": 140,
        "sort": ("category", "fact"),
    },
    "idea": {
        "text": "summary",
        "output": "ideas.json",
        "required": [
            "name",
            "summary",
            "shows_up_in",
            "socratic_prompt",
            "explainer_title",
            "explainer_type",
            "category",
            "difficulty",
            "rating",
            "source",
            "source_url",
        ],
        "categories": IDEA_CATEGORIES,
        "max_length": 200,
        "receipt_limit": 140,
        "sort": ("category", "difficulty", "name"),
    },
}


def _snapshots(type_name: str):
    """Yield the JSONL snapshot files for a type, sorted for determinism."""
    return sorted((SOURCES_DIR / type_name).glob("*.jsonl"))


def process(type_name: str):
    cfg = TYPES[type_name]
    required = cfg["required"]
    text_field = cfg["text"]
    entries: list[dict] = []
    seen: set[str] = set()
    kept_by_source: dict[str, int] = defaultdict(int)
    drops: dict[str, int] = defaultdict(int)

    for snapshot in _snapshots(type_name):
        for lineno, line in enumerate(snapshot.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} is not valid JSON")

            missing = [f for f in required if not raw.get(f)]
            if missing:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} missing {missing}")
            if raw["rating"] not in RATINGS:
                sys.exit(
                    f"FAIL: {snapshot.name}:{lineno} bad rating {raw['rating']!r}"
                )
            if "difficulty" in raw and raw["difficulty"] not in DIFFICULTIES:
                sys.exit(
                    f"FAIL: {snapshot.name}:{lineno} bad difficulty {raw['difficulty']!r}"
                )
            allowed_cats = cfg.get("categories")
            if allowed_cats and raw.get("category") not in allowed_cats:
                sys.exit(
                    f"FAIL: {snapshot.name}:{lineno} bad category {raw.get('category')!r}"
                )
            url = raw.get("source_url")
            if url is not None and (
                not isinstance(url, str) or not url.startswith(("http://", "https://"))
            ):
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad source_url {url!r}")
            if "explainer_type" in raw and (
                not isinstance(raw["explainer_type"], str)
                or raw["explainer_type"] not in EXPLAINER_TYPES
            ):
                sys.exit(
                    f"FAIL: {snapshot.name}:{lineno} bad explainer_type "
                    f"{raw['explainer_type']!r}"
                )
            if "shows_up_in" in raw and (
                not isinstance(raw["shows_up_in"], list)
                or not raw["shows_up_in"]
                or not all(isinstance(s, str) and s.strip() for s in raw["shows_up_in"])
            ):
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad shows_up_in")

            raw[text_field] = clean_text(raw[text_field])
            max_len = cfg.get("max_length")
            if max_len and len(raw[text_field]) > max_len:
                sys.exit(
                    f"FAIL: {snapshot.name}:{lineno} {text_field} length "
                    f"{len(raw[text_field])} exceeds max_length {max_len}"
                )
            key = normalize_for_key(raw[text_field])[:120]
            if key in seen:
                drops["duplicates"] += 1
                continue
            seen.add(key)

            raw.setdefault("lang", "en")
            entries.append(raw)
            kept_by_source[raw["source"]] += 1

    entries.sort(key=lambda e: tuple(str(e.get(k, "")) for k in cfg["sort"]))
    return entries, dict(kept_by_source), dict(drops)


def stats(type_name: str, entries: list[dict], kept_by_source: dict, drops: dict) -> dict:
    rating_counts: dict[str, int] = defaultdict(int)
    category_counts: dict[str, int] = defaultdict(int)
    difficulty_counts: dict[str, int] = defaultdict(int)
    for e in entries:
        rating_counts[e["rating"]] += 1
        if e.get("category"):
            category_counts[e["category"]] += 1
        if e.get("difficulty"):
            difficulty_counts[e["difficulty"]] += 1
    st = {
        "total_entries": len(entries),
        "by_source": kept_by_source,
        "rating_breakdown": dict(rating_counts),
        "build_drops": drops,
    }
    # Surface the breakdowns the type actually has — puzzles carry both,
    # facts may carry category, quote types carry neither. Order by the
    # canonical sequence (category whitelist, easy<medium<hard) not alphabet.
    if category_counts:
        st["category_breakdown"] = _order_counts(
            category_counts, TYPES[type_name].get("categories", [])
        )
    if difficulty_counts:
        st["difficulty_breakdown"] = _order_counts(difficulty_counts, DIFFICULTY_ORDER)
    cfg = TYPES[type_name]
    if entries:
        text_field = cfg["text"]
        lengths = sorted(len(e[text_field]) for e in entries)
        length_stats = {
            "min": lengths[0],
            "median": lengths[len(lengths) // 2],
            "max": lengths[-1],
        }
        receipt_limit = cfg.get("receipt_limit")
        if receipt_limit:
            length_stats["receipt_limit"] = receipt_limit
            length_stats["within_receipt_limit"] = sum(
                1 for n in lengths if n <= receipt_limit
            )
        st["text_length"] = length_stats
    return st


def build(type_name: str) -> dict | None:
    """Build a flat type's `dist/` file. Returns the per-type stats dict, or
    None if the type has no snapshots yet (nothing to build).
    """
    if type_name not in TYPES:
        sys.exit(f"unknown type {type_name!r} — known: {', '.join(TYPES)}")
    if not _snapshots(type_name):
        print(f"{type_name + ':':<11} no sources/{type_name}/*.jsonl — skipped")
        return None

    cfg = TYPES[type_name]
    entries, kept_by_source, drops = process(type_name)
    write_json(DIST_DIR / cfg["output"], entries)
    st = stats(type_name, entries, kept_by_source, drops)
    print(
        f"{type_name + ':':<11} {st['total_entries']:,} entries  "
        f"sources={st['by_source']}  ratings={st['rating_breakdown']}"
    )
    return st


def verify(type_name: str) -> None:
    cfg = TYPES[type_name]
    path = DIST_DIR / cfg["output"]
    if not path.exists():
        print(f"{type_name + ':':<11} no {path.name} — skipped")
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        sys.exit(f"FAIL: {path.name} is not a JSON array")
    for i, e in enumerate(data):
        missing = [f for f in cfg["required"] if not e.get(f)]
        if missing:
            sys.exit(f"FAIL: {path.name}[{i}] missing {missing}")
        if e["rating"] not in RATINGS:
            sys.exit(f"FAIL: {path.name}[{i}] bad rating {e['rating']!r}")
        if "difficulty" in e and e["difficulty"] not in DIFFICULTIES:
            sys.exit(f"FAIL: {path.name}[{i}] bad difficulty {e['difficulty']!r}")
        allowed_cats = cfg.get("categories")
        if allowed_cats and e.get("category") not in allowed_cats:
            sys.exit(f"FAIL: {path.name}[{i}] bad category {e.get('category')!r}")
        url = e.get("source_url")
        if url is not None and (
            not isinstance(url, str) or not url.startswith(("http://", "https://"))
        ):
            sys.exit(f"FAIL: {path.name}[{i}] bad source_url {url!r}")
        if "explainer_type" in e and (
            not isinstance(e["explainer_type"], str)
            or e["explainer_type"] not in EXPLAINER_TYPES
        ):
            sys.exit(
                f"FAIL: {path.name}[{i}] bad explainer_type {e['explainer_type']!r}"
            )
        if "shows_up_in" in e and (
            not isinstance(e["shows_up_in"], list)
            or not e["shows_up_in"]
            or not all(isinstance(s, str) and s.strip() for s in e["shows_up_in"])
        ):
            sys.exit(f"FAIL: {path.name}[{i}] bad shows_up_in")
        max_len = cfg.get("max_length")
        text_field = cfg["text"]
        if max_len and len(e[text_field]) > max_len:
            sys.exit(
                f"FAIL: {path.name}[{i}] {text_field} length "
                f"{len(e[text_field])} exceeds max_length {max_len}"
            )
    print(f"{type_name} verify ok — {len(data)} entries")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--verify"]
    if not args:
        sys.exit(f"usage: python src/flat.py [--verify] <{'|'.join(TYPES)}>")
    if "--verify" in sys.argv[1:]:
        verify(args[0])
    else:
        build(args[0])
