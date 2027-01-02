"""The reading pipeline: short stories and poems with their full text.

Reads what the out-of-band scripts committed under `sources/<kind>/` and writes
`dist/stories.json` and `dist/poems.json` (a flat index each), one XHTML file per
piece in `dist/story/` and `dist/poem/`, and `dist/reading.css`.

  picks.json    what's in, and where it came from  (by hand)
  texts.json    + text/*.xhtml                     (fetch_texts.py)
  ratings.json  age, rating, content notes         (rate_texts.py)
  tags.json     category and tag probabilities     (tag_texts.py)
  blurbs.json   stories only                       (blurb_stories.py)
  notes.json    poems only, where there is one     (note_poems.py)

Design: docs/reading.md.
"""

import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from common import DIST_DIR, RATING_ORDER, ROOT, SOURCES_DIR, write_json

CONFIG = json.loads((ROOT / "decisions" / "reading-tags.json").read_text(encoding="utf-8"))
CSS = ROOT / "src" / "reading.css"
REQUIRED = ["slug", "title", "author", "category", "tags", "rating", "age_from", "content_notes", "hook", "words", "lang", "source", "source_url", "free_in", "path"]
KINDS = {
    "story": {"output": "stories.json", "text": "path", "required": [*REQUIRED, "blurb"]},
    "poem": {"output": "poems.json", "text": "text", "required": [*REQUIRED, "lines", "text"]},
}
# What a person can set in `picks.json` over the model's answer.
BY_HAND = ["rating", "age_from", "slurs", "stereotypes", "hook"]
# Output order. Anything not listed here stays out of dist/.
FIELDS = ["slug", "title", "author", "died", "translator", "translator_died", "translated_from", "title_original", "published", "series", "excerpt_of",
          "category", "tags", "rating", "age_from", "reading", "scary", "content_notes", "hook", "blurb", "words", "lines", "text",
          "note", "note_source_url", "lang", "source", "source_url", "free_in", "path"]  # fmt: skip
TAGS_ALLOWED = {"p", "div", "section", "span", "blockquote", "h3", "h4", "h5", "hgroup", "header", "footer", "hr", "br", "i", "em", "b", "strong", "q", "cite",
                "abbr", "sup", "a", "ul", "ol", "li", "table", "tbody", "thead", "tr", "td", "th", "article", "small", "sub", "var", "caption", "tfoot"}  # fmt: skip


def load(kind: str, name: str) -> dict | list:
    path = SOURCES_DIR / kind / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def text_hash(kind: str, slug: str) -> str:
    """Stored with every rating, tag, blurb and note, to tell when the text changed under it."""
    return hashlib.sha256((SOURCES_DIR / kind / "text" / f"{slug}.xhtml").read_bytes()).hexdigest()[:12]


def pick_category(pick: dict, judged: dict) -> str:
    """A category set by hand in `picks.json` wins over Jev's likeliest."""
    return pick.get("category") or max(judged["category"], key=judged["category"].get)


def pick_tags(pick: dict, judged: dict, category: str) -> list[str]:
    """Tags set by hand in `picks.json`, or the likeliest over the cutoff, minus
    any the category already says. When none make it, the single likeliest, if
    it's at least a fair bet."""
    if "tags" in pick:
        return pick["tags"]
    said = CONFIG["implied_by_category"].get(category, [])
    ranked = sorted((-p, t) for t, p in judged["tags"].items() if t not in said)
    over = [t for p, t in ranked if -p >= CONFIG["cutoff_for"].get(t, CONFIG["tag_at_or_above"])]
    return over[: CONFIG["max_tags"]] or [t for p, t in ranked[:1] if -p >= CONFIG["tag_fallback_at"] and t not in CONFIG["cutoff_for"]]


def _row(pick: dict, text: dict, rating: dict, judged: dict, blurb: dict, note: dict) -> dict:
    category = pick_category(pick, judged)
    rating = rating | {k: pick[k] for k in BY_HAND if k in pick}
    notes = list(rating["content_notes"])
    # The words themselves stay in the text and in ratings.json. A parent gets told.
    notes += ["racist language"] if rating["slurs"] else []
    notes += ["racial or national stereotypes"] if rating["stereotypes"] else []
    row = text | {k: rating[k] for k in ("rating", "age_from", "reading", "scary", "hook")}
    row |= {"content_notes": notes, "category": category, "tags": pick_tags(pick, judged, category)}
    if blurb.get("blurb"):
        row["blurb"] = blurb["blurb"]
    if note.get("note") and not note["problems"]:
        row |= {"note": note["note"]} | ({"note_source_url": note["source_url"]} if note.get("source_url") else {})
    return {k: row[k] for k in FIELDS if k in row}


def build(kind: str) -> dict | None:
    texts = load(kind, "texts")
    if not texts:
        print(f"{kind}: nothing fetched, skipping")
        return None
    ratings, tags, blurbs, notes = (load(kind, n) for n in ("ratings", "tags", "blurbs", "notes"))
    if missing := [t["slug"] for t in texts if t["slug"] not in ratings or t["slug"] not in tags]:
        sys.exit(f"FAIL: {kind}: not rated or tagged: {missing}")
    if bad := [s for s, b in blurbs.items() if b["problems"]]:
        sys.exit(f"FAIL: {kind}: blurbs with problems: {bad}")
    picks = {p["slug"]: p for p in load(kind, "picks")}
    if set(picks) != {t["slug"] for t in texts}:
        sys.exit(f"FAIL: {kind}: picks.json and texts.json differ, run fetch_texts.py: {sorted(set(picks) ^ {t['slug'] for t in texts})}")
    for name, rows in (("ratings", ratings), ("tags", tags), ("blurbs", blurbs), ("notes", notes)):
        if stale := [s for s in picks if s in rows and rows[s].get("text") != text_hash(kind, s)]:
            print(f"{kind}: text changed since {name}.json was made: {stale}", file=sys.stderr)
    if held := [s for s, n in notes.items() if n["problems"]]:
        print(f"{kind}: notes left out, they have problems: {held}", file=sys.stderr)
    rows = sorted((_row(picks[t["slug"]], t, ratings[t["slug"]], tags[t["slug"]], blurbs.get(t["slug"], {}), notes.get(t["slug"], {})) for t in texts), key=lambda r: r["slug"])
    write_json(DIST_DIR / KINDS[kind]["output"], rows)
    folder = DIST_DIR / kind
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(SOURCES_DIR / kind / "text", folder)
    shutil.copyfile(CSS, DIST_DIR / CSS.name)
    print(f"{kind}: {len(rows)} entries, {sum(r['words'] for r in rows):,} words")
    return {
        "total_entries": len(rows),
        "total_words": sum(r["words"] for r in rows),
        "rating_breakdown": dict(Counter(r["rating"] for r in rows).most_common()),
        "category_breakdown": dict(Counter(r["category"] for r in rows).most_common()),
    }


def markup_problems(path: Path, pictures: bool = False) -> list[str]:
    """What would stop a fragment dropping into an EPUB chapter unchanged: see
    "what chota can rely on" in docs/reading.md. Only
    `classic_puzzles.py` and `survival.py` allow pictures."""
    tags = TAGS_ALLOWED | ({"figure", "figcaption", "img"} if pictures else set())
    attributes = {"class", "id", "href", "lang"} | ({"src", "alt"} if pictures else set())
    raw = path.read_text(encoding="utf-8")
    try:
        root = ET.fromstring(raw)  # also fails on &nbsp; and friends
    except ET.ParseError as exc:
        return [f"not XML: {exc}"]
    out = [f"<{t}>" for t in sorted({e.tag for e in root.iter()} - tags)]
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    links = [e.get("href") for e in root.iter() if e.get("href")]
    out += [f"attribute {a}" for e in root.iter() for a in e.attrib if a not in attributes]
    out += [f"id doesn't start with the slug: {i}" for i in ids if not i.startswith(path.stem + "-")]
    out += [f"id used twice: {i}" for i, n in Counter(ids).items() if n > 1]
    out += [f"link goes nowhere: {h}" for h in links if h.removeprefix("#") not in ids or not h.startswith("#")]
    return out


def verify(kind: str) -> None:
    cfg = KINDS[kind]
    path = DIST_DIR / cfg["output"]
    if not path.exists():
        print(f"{kind}: not built, skipping")
        return
    rows = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    for r in rows:
        problems += [f"{r.get('slug')}: no {f}" for f in cfg["required"] if r.get(f) in (None, "")]
        if r["rating"] not in RATING_ORDER:
            problems.append(f"{r['slug']}: rating {r['rating']!r}")
        if r["category"] not in CONFIG["category"][kind]["options"]:
            problems.append(f"{r['slug']}: category {r['category']!r}")
        problems += [f"{r['slug']}: tag {t!r}" for t in r["tags"] if t not in CONFIG["tags"]["options"]]
    have = {f"{kind}/{f.name}" for f in (DIST_DIR / kind).iterdir()}
    listed = [r["path"] for r in rows]
    problems += [f"no file for {p}" for p in listed if p not in have] + [f"no row for {p}" for p in sorted(have - set(listed))]
    if len(set(listed)) != len(listed):
        problems.append("a slug is used twice")
    problems += [f"{f.stem}: {p}" for f in sorted((DIST_DIR / kind).glob("*.xhtml")) for p in markup_problems(f)]
    if problems:
        sys.exit(f"FAIL: {kind}:\n  " + "\n  ".join(problems))
    print(f"{kind}: {len(rows)} entries, {len(have)} files, all fine")
