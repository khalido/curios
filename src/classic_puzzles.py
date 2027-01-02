"""The classic-puzzle pipeline: puzzles from old books, with their pictures.

Reads what `fetch_classic_puzzles.py` committed under `sources/classic-puzzle/`
and writes `dist/classic-puzzles.json` (a flat index) and `dist/classic-puzzle/`:
one XHTML file for each question, one for each answer, and the pictures both use.

  picks.json   what's in, its hint, and how the answer was checked  (by hand)
  texts.json   + text/                                              (fetch_classic_puzzles.py)

Design: docs/classic-puzzles.md.
"""

import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter

from common import DIFFICULTIES, DIST_DIR, RATING_ORDER, SOURCES_DIR, write_json
from flat import PUZZLE_CATEGORIES
from reading import markup_problems

KIND = "classic-puzzle"
OUTPUT = "classic-puzzles.json"
TEXT_FIELD = "path"
REQUIRED = ["slug", "title", "author", "book", "number", "published", "category", "tags", "needs", "difficulty", "rating", "age_from", "content_notes", "hint",
            "checked", "words", "answer_words", "images", "lang", "source", "source_url", "free_in", "path", "answer_path"]  # fmt: skip
# Output order. `answer_note` is a line to print after the answer, where it needs one.
FIELDS = ["slug", "title", "author", "died", "series", "book", "number", "published", "category", "tags", "needs", "difficulty", "rating", "age_from",
          "content_notes", "hint", "checked", "answer_note", "words", "answer_words", "images", "lang", "source", "source_url", "free_in", "path",
          "answer_path"]  # fmt: skip
NEEDS = {"paper", "coins", "counters", "matches", "scissors", "compasses"}


def load(name: str) -> dict:
    return json.loads((SOURCES_DIR / KIND / f"{name}.json").read_text(encoding="utf-8"))


def fetch_hash(pick: dict) -> str:
    """Changes when a pick's words or pictures have to be fetched again."""
    used = {k: pick.get(k) for k in ("title", "book", "number", "images", "not_ours")}
    return hashlib.sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()[:12]


def _row(pick: dict, book: dict, text: dict) -> dict:
    slug = pick["slug"]
    row = pick | {"author": book["author"], "died": book["died"], "book": book["title"], "published": book["published"]}
    row |= {"words": text["words"], "answer_words": text["answer_words"]}
    row["images"] = [i | {"file": f"{KIND}/images/{i['file']}"} for i in text["images"]]
    row |= {"lang": "en", "source": "gutenberg", "source_url": f"https://www.gutenberg.org/ebooks/{book['gutenberg_id']}", "free_in": "US"}
    row |= {"path": f"{KIND}/{slug}.xhtml", "answer_path": f"{KIND}/{slug}-answer.xhtml"}
    return {k: row[k] for k in FIELDS if k in row}


def build() -> dict:
    picks, texts = load("picks"), load("texts")
    if differ := {p["slug"] for p in picks["puzzles"]} ^ set(texts):
        sys.exit(f"FAIL: {KIND}: picks.json and texts.json differ, run fetch_classic_puzzles.py: {sorted(differ)}")
    for p in picks["puzzles"]:
        if unknown := set(p) - set(FIELDS) - {"not_ours"}:
            sys.exit(f"FAIL: {KIND}: {p['slug']}: unknown in picks.json: {sorted(unknown)}")
        if texts[p["slug"]]["pick"] != fetch_hash(p):
            sys.exit(f"FAIL: {KIND}: {p['slug']} changed in picks.json since it was fetched, run fetch_classic_puzzles.py")
    rows = sorted((_row(p, picks["books"][p["book"]], texts[p["slug"]]) for p in picks["puzzles"]), key=lambda r: r["slug"])
    write_json(DIST_DIR / OUTPUT, rows)
    shutil.rmtree(DIST_DIR / KIND, ignore_errors=True)
    shutil.copytree(SOURCES_DIR / KIND / "text", DIST_DIR / KIND)
    print(f"{KIND}: {len(rows)} entries, {sum(len(r['images']) for r in rows)} pictures")
    return {
        "total_entries": len(rows),
        "rating_breakdown": dict(Counter(r["rating"] for r in rows).most_common()),
        "category_breakdown": dict(Counter(r["category"] for r in rows).most_common()),
        "difficulty_breakdown": dict(Counter(r["difficulty"] for r in rows).most_common()),
    }


def verify() -> None:
    rows = json.loads((DIST_DIR / OUTPUT).read_text(encoding="utf-8"))
    problems, listed = [], []
    for r in rows:
        slug = r.get("slug")
        problems += [f"{slug}: no {f}" for f in REQUIRED if r.get(f) in (None, "")]
        for field, allowed in (("rating", RATING_ORDER), ("category", PUZZLE_CATEGORIES), ("difficulty", DIFFICULTIES)):
            if r[field] not in allowed:
                problems.append(f"{slug}: {field} {r[field]!r}")
        problems += [f"{slug}: needs {n!r}" for n in r["needs"] if n not in NEEDS]
        if len(r["hint"]) > 125:
            problems.append(f"{slug}: hint is {len(r['hint'])} characters")
        problems += [f"{slug}: {i['file']} has no description" for i in r["images"] if not i["alt"]]
        listed += [r["path"], r["answer_path"], *(i["file"] for i in r["images"])]
        for path, where in ((r["path"], "question"), (r["answer_path"], "answer")):
            if not (file := DIST_DIR / path).exists():
                continue
            problems += [f"{file.stem}: {p}" for p in markup_problems(file, pictures=True)]
            shown = [f"{KIND}/{e.get('src')}" for e in ET.parse(file).iter("img")]
            if shown != [i["file"] for i in r["images"] if i["in"] == where]:
                problems.append(f"{file.stem}: shows {shown}, not the pictures in the index")
    have = {str(f.relative_to(DIST_DIR)) for f in (DIST_DIR / KIND).rglob("*") if f.is_file()}
    problems += [f"no file for {p}" for p in listed if p not in have] + [f"no row for {p}" for p in sorted(have - set(listed))]
    if len(set(listed)) != len(listed):
        problems.append("a slug is used twice")
    if problems:
        sys.exit(f"FAIL: {KIND}:\n  " + "\n  ".join(problems))
    print(f"{KIND}: {len(rows)} entries, {len(have)} files, all fine")
