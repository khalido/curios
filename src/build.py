"""Build runner — produces every quote dataset in `dist/`.

Each dataset has its own pipeline:
  - clock       → dist/clock-quotes.json   (minute-keyed, src/clock.py)
  - on-this-day → dist/on-this-day.json    (calendar-keyed, src/on_this_day.py)
  - tv          → dist/tv-quotes.json      (flat, src/flat.py)
  - movie       → dist/movie-quotes.json   (flat, src/flat.py)
  - book        → dist/book-quotes.json    (flat, src/flat.py)
  - comic       → dist/comic-quotes.json   (flat, src/flat.py)
  - puzzle      → dist/puzzles.json        (flat, src/flat.py)
  - fact        → dist/facts.json          (flat, src/flat.py)
  - idea        → dist/ideas.json          (flat, src/flat.py)
  - story       → dist/stories.json        (flat index + dist/story/*.xhtml, src/reading.py)
  - poem        → dist/poems.json          (flat index + dist/poem/*.xhtml, src/reading.py)
  - classic-puzzle → dist/classic-puzzles.json (flat index + dist/classic-puzzle/, src/classic_puzzles.py)
  - survival    → dist/survival.json       (flat index + dist/survival/, src/survival.py)

`dist/stats.json` aggregates coverage and counts for every type.

Usage:
    uv run python src/build.py                 # build everything
    uv run python src/build.py --only tv       # build one type
    uv run python src/build.py --no-fetch      # use committed clock sources/
    uv run python src/build.py --verify        # sanity-check the outputs
"""

import json
import sys

import classic_puzzles
import clock
import flat
import on_this_day
import reading
import survival
from common import DIST_DIR, write_json

FLAT_TYPES = list(flat.TYPES)  # tv, movie, book, comic, puzzle, fact, idea
CARDS = {m.KIND: m for m in (classic_puzzles, survival)}  # old pages with pictures, one module each
ALL_TYPES = ["clock", "on-this-day", *FLAT_TYPES, *reading.KINDS, *CARDS]

RAW_BASE = "https://raw.githubusercontent.com/khalido/curios/refs/heads/main/dist/"

# Presentation metadata for the dist/index.json catalog — the human-readable
# blurb and the file's shape. File names, required fields, and the primary text
# field aren't repeated here; they come from each pipeline's own config
# (clock.* constants, on_this_day.* constants, flat.TYPES) so there's one source
# of truth per dataset.
CATALOG = {
    "clock": {
        "shape": "keyed",  # { "HH:MM": [entry, ...] }
        "key": "HH:MM",
        "description": "Literary quotes that mention a time of day — for literary clocks.",
    },
    "on-this-day": {
        "shape": "keyed",  # { "MM-DD": [entry, ...] }
        "key": "MM-DD",
        "description": "Curated historical, science, and invention milestones for every calendar day.",
    },
    "tv": {"shape": "flat", "description": "Quotes from TV shows, tagged with show, speaker, episode."},
    "movie": {"shape": "flat", "description": "Movie quotes."},
    "book": {"shape": "flat", "description": "General (non-time-keyed) book quotes."},
    "comic": {"shape": "flat", "description": "Quotes from comic strips, with speaker and strip date."},
    "puzzle": {"shape": "flat", "description": "Puzzles and riddles, with Socratic hints and answers."},
    "fact": {"shape": "flat", "description": "Short interesting facts."},
    "idea": {
        "shape": "flat",
        "description": "Foundational math and cross-domain polymath ideas, with Socratic prompts and curated explainers.",
    },
    "story": {
        "shape": "flat",
        "description": "Short stories with age, content notes and a blurb. Free in the US or Pakistan: see `free_in`. Full text in story/<slug>.xhtml, styles in reading.css.",
    },
    "poem": {
        "shape": "flat",
        "description": "Public-domain poems with a short note. Plain text in the index, typeset in poem/<slug>.xhtml, styles in reading.css.",
    },
    "classic-puzzle": {
        "shape": "flat",
        "description": "Puzzles from old books, with their pictures, a hint and the answer. Question and answer are separate files in classic-puzzle/, styles in reading.css.",
    },
    "survival": {
        "shape": "flat",
        "description": "Old survival advice, word for word with its pictures, beside what we'd do now. One finished card each in survival/<slug>.xhtml, styles in reading.css.",
    },
}


def build_index(all_stats: dict) -> dict:
    """Assemble dist/index.json — a machine-readable catalog of the built
    datasets: filename, fetch URL, shape, schema, and counts. Driven by which
    output files actually exist in dist/, so it reflects the full set
    regardless of an `--only` build. Planned-but-unsourced types are omitted.
    """
    datasets: dict[str, dict] = {}
    for t in ALL_TYPES:
        meta = CATALOG.get(t)
        if meta is None:
            # A type with no catalog blurb can't be described — skip it rather
            # than crash the build. (Every current type is covered.)
            continue
        if t == "clock":
            filename, required, text = clock.OUTPUT.name, clock.REQUIRED, clock.TEXT_FIELD
        elif t == "on-this-day":
            filename, required, text = (
                on_this_day.OUTPUT.name,
                on_this_day.REQUIRED,
                on_this_day.TEXT_FIELD,
            )
        elif t in reading.KINDS:
            cfg = reading.KINDS[t]
            filename, required, text = cfg["output"], cfg["required"], cfg["text"]
        elif t in CARDS:
            filename, required, text = CARDS[t].OUTPUT, CARDS[t].REQUIRED, CARDS[t].TEXT_FIELD
        else:
            cfg = flat.TYPES[t]
            filename, required, text = cfg["output"], cfg["required"], cfg["text"]
        if not (DIST_DIR / filename).exists():
            continue

        entry = {
            "file": filename,
            "url": RAW_BASE + filename,
            "shape": meta["shape"],
        }
        if "key" in meta:
            entry["key"] = meta["key"]
        entry["description"] = meta["description"]
        st = all_stats.get(t)
        if st:
            entry["total_entries"] = st["total_entries"]
            entry["rating_breakdown"] = st.get("rating_breakdown", {})
            for extra in ("category_breakdown", "difficulty_breakdown"):
                if extra in st:
                    entry[extra] = st[extra]
        entry["fields"] = {"required": required, "text": text}
        datasets[t] = entry

    index = {
        "name": "curios",
        "description": "A curated library of content datasets for dashboards, kiosks, and daily briefs.",
        "schema_version": 1,
        "base_url": RAW_BASE,
        "stats_url": RAW_BASE + "stats.json",
        "datasets": datasets,
    }
    # books.json and authors.json are optional companions to the clock dataset,
    # produced by enrich_books.py / enrich_authors.py (not the build) — list
    # whichever exist so consumers can discover them for popovers, while
    # keeping them out of `datasets` (metadata, not quote sets).
    companions: dict[str, dict] = {}
    if (DIST_DIR / "books.json").exists():
        companions["books"] = {
            "file": "books.json",
            "url": RAW_BASE + "books.json",
            "shape": "keyed",
            "key": "title",
            "description": "Open Library + Wikipedia metadata, popover blurbs, and tidbits enriching the clock dataset, keyed by quote title.",
        }
    if (DIST_DIR / "authors.json").exists():
        companions["authors"] = {
            "file": "authors.json",
            "url": RAW_BASE + "authors.json",
            "shape": "keyed",
            "key": "author",
            "description": "Open Library + Wikipedia metadata, popover blurbs, and tidbits for clock authors, keyed by author name.",
        }
    if companions:
        index["companions"] = companions
    return index


def main() -> None:
    args = sys.argv[1:]

    only = None
    if "--only" in args:
        i = args.index("--only")
        try:
            only = args[i + 1]
        except IndexError:
            sys.exit("--only needs a type: " + ", ".join(ALL_TYPES))
        if only not in ALL_TYPES:
            sys.exit(f"unknown type {only!r} — known: {', '.join(ALL_TYPES)}")
    types = [only] if only else ALL_TYPES

    if "--verify" in args:
        for t in types:
            if t == "clock":
                clock.verify()
            elif t == "on-this-day":
                on_this_day.verify()
            elif t in reading.KINDS:
                reading.verify(t)
            elif t in CARDS:
                CARDS[t].verify()
            else:
                flat.verify(t)
        return

    fetch = "--no-fetch" not in args
    all_stats: dict[str, dict] = {}
    for t in types:
        if t == "clock":
            all_stats["clock"] = clock.build(fetch=fetch)
        elif t == "on-this-day":
            st = on_this_day.build()
            if st is not None:
                all_stats["on-this-day"] = st
        elif t in reading.KINDS:
            st = reading.build(t)
            if st is not None:
                all_stats[t] = st
        elif t in CARDS:
            all_stats[t] = CARDS[t].build()
        else:
            st = flat.build(t)
            if st is not None:
                all_stats[t] = st

    # stats.json always reflects the full set of outputs — merge into any
    # existing file so an `--only` build doesn't drop the other types' stats.
    out = DIST_DIR / "stats.json"
    if out.exists() and only:
        merged = json.loads(out.read_text(encoding="utf-8"))
        merged.update(all_stats)
        all_stats = merged
    write_json(out, all_stats)

    # index.json — the consumer-facing catalog, derived from the merged stats
    # and whichever outputs exist in dist/.
    write_json(DIST_DIR / "index.json", build_index(all_stats))


if __name__ == "__main__":
    main()
