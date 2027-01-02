"""The survival pipeline: old survival advice beside what we'd do now.

Reads `sources/survival/` and writes `dist/survival.json` (a flat index) and
`dist/survival/`: one finished XHTML card for each skill, and its pictures.

  picks.json       the books, and every card       (by hand)
  cards/*.xhtml    our words, in order             (by hand)
  drawings/*.svg   our drawings                    (by hand)
  texts.json       + old/, images/                 (fetch_survival.py)

A card is one file, already in order, so that nobody can print dangerous old
advice without ours in front of it. Design: docs/survival.md.
"""

import hashlib
import html
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter

from common import DIST_DIR, RATING_ORDER, SOURCES_DIR, write_json
from reading import markup_problems

KIND = "survival"
OUTPUT = "survival.json"
TEXT_FIELD = "path"
SOURCE = SOURCES_DIR / KIND
REQUIRED = ["slug", "title", "hook", "author", "book", "published", "category", "tags", "needs", "rating", "age_from", "content_notes", "old_advice",
            "sources", "checked", "words", "images", "lang", "source", "source_url", "free_in", "path"]  # fmt: skip
# `quoted` is true when the author is quoted in somebody else's book.
FIELDS = ["slug", "title", "hook", "author", "died", "book", "quoted", "published", "category", "tags", "needs", "rating", "age_from", "content_notes", "old_advice",
          "sources", "checked", "words", "images", "lang", "source", "source_url", "free_in", "path"]  # fmt: skip
ONLY_IN_PICKS = {"start", "end", "fixes", "captions", "turned_down"}
CATEGORIES = {"knots", "finding-your-way", "tracks", "camp", "safety"}
COULD_HURT = {"camp", "safety"}  # needs a current official source, and our steps first: see docs/curating.md
OLD_ADVICE = ["holds", "dated", "dangerous"]
OLD_PAGE = '<blockquote class="old" />'  # where a card in cards/ wants the old page


def load(name: str) -> dict:
    return json.loads((SOURCE / f"{name}.json").read_text(encoding="utf-8"))


def fetch_hash(pick: dict) -> str:
    """Changes when a card's old words or any of its pictures have to be made again."""
    used = {k: pick.get(k) for k in ("book", "start", "end", "fixes", "captions", "images")}
    drawing = SOURCE / "drawings" / f"{pick['slug']}.svg"
    used["drawing"] = drawing.read_text(encoding="utf-8") if drawing.exists() else None
    return hashlib.sha256(json.dumps(used, sort_keys=True).encode()).hexdigest()[:12]


def card(pick: dict, book: dict) -> str:
    """Our words with the old page put in."""
    ours = (SOURCE / "cards" / f"{pick['slug']}.xhtml").read_text(encoding="utf-8")
    if ours.count(OLD_PAGE) != 1:
        sys.exit(f"FAIL: {KIND}: cards/{pick['slug']}.xhtml needs {OLD_PAGE} once")
    history = pick["old_advice"] == "dangerous"
    by = f"{html.escape(book['author'])}{', quoted in' if book.get('quoted') else ','} <i>{html.escape(book['title'])}</i>, {book['published']}"
    old = (SOURCE / "old" / f"{pick['slug']}.xhtml").read_text(encoding="utf-8").strip()
    return ours.replace(OLD_PAGE, f'<blockquote class="old{" history" if history else ""}">\n<p class="by">{"<b>History: don’t do this.</b> " if history else ""}{by}</p>\n{old}\n</blockquote>')


def _row(pick: dict, book: dict, text: dict, body: str) -> dict:
    row = pick | {"author": book["author"], "died": book["died"], "book": book["title"], "published": book["published"]}
    row |= {"quoted": True} if book.get("quoted") else {}
    row["words"] = len(" ".join(ET.fromstring(body).itertext()).split())
    row["images"] = [{"file": f"{KIND}/images/{i['file']}"} | {k: i[k] for k in ("alt", "by", "width", "height")} for i in text["images"]]
    row |= {"lang": "en", "source": "gutenberg", "source_url": f"https://www.gutenberg.org/ebooks/{book['gutenberg_id']}", "free_in": "US", "path": f"{KIND}/{pick['slug']}.xhtml"}
    return {k: row[k] for k in FIELDS if k in row}


def build() -> dict:
    picks, texts = load("picks"), load("texts")
    if differ := {p["slug"] for p in picks["cards"]} ^ set(texts):
        sys.exit(f"FAIL: {KIND}: picks.json and texts.json differ, run fetch_survival.py: {sorted(differ)}")
    shutil.rmtree(DIST_DIR / KIND, ignore_errors=True)
    shutil.copytree(SOURCE / "images", DIST_DIR / KIND / "images")
    rows = []
    for p in sorted(picks["cards"], key=lambda p: p["slug"]):
        if unknown := set(p) - set(FIELDS) - ONLY_IN_PICKS:
            sys.exit(f"FAIL: {KIND}: {p['slug']}: unknown in picks.json: {sorted(unknown)}")
        if texts[p["slug"]]["pick"] != fetch_hash(p):
            sys.exit(f"FAIL: {KIND}: {p['slug']} or its drawing changed since it was fetched, run fetch_survival.py")
        body = card(p, picks["books"][p["book"]])
        (DIST_DIR / KIND / f"{p['slug']}.xhtml").write_text(body, encoding="utf-8")
        rows.append(_row(p, picks["books"][p["book"]], texts[p["slug"]], body))
    write_json(DIST_DIR / OUTPUT, rows)
    print(f"{KIND}: {len(rows)} entries, {sum(len(r['images']) for r in rows)} pictures")
    return {
        "total_entries": len(rows),
        "rating_breakdown": dict(Counter(r["rating"] for r in rows).most_common()),
        "category_breakdown": dict(Counter(r["category"] for r in rows).most_common()),
    }


def order_problems(root: ET.Element, category: str, old_advice: str) -> list[str]:
    """Old advice that could hurt somebody never comes before our steps."""
    blocks = list(root)
    old = next((i for i, e in enumerate(blocks) if "old" in e.get("class", "").split()), None)
    if old is None:
        return ["no old page"]
    out = []
    if (category in COULD_HURT or old_advice == "dangerous") and not any(e.get("class") == "ours" and e.find(".//li") is not None for e in blocks[:old]):
        out.append("the old page comes before what to do now")
    if old_advice == "dangerous" and "history" not in blocks[old].get("class", "").split():
        out.append("dangerous old advice isn't marked as history")
    return out


def verify() -> None:
    rows = json.loads((DIST_DIR / OUTPUT).read_text(encoding="utf-8"))
    problems, listed = [], []
    for r in rows:
        slug = r.get("slug")
        problems += [f"{slug}: no {f}" for f in REQUIRED if r.get(f) in (None, "")]
        for field, allowed in (("rating", RATING_ORDER), ("category", CATEGORIES), ("old_advice", OLD_ADVICE)):
            if r[field] not in allowed:
                problems.append(f"{slug}: {field} {r[field]!r}")
        if not r["sources"] and (r["category"] in COULD_HURT or r["old_advice"] == "dangerous"):
            problems.append(f"{slug}: needs a current official source")
        problems += [f"{slug}: source without {f}" for s in r["sources"] for f in ("name", "url", "read") if not s.get(f)]
        problems += [f"{slug}: {i['file']} has no description" for i in r["images"] if not i["alt"]]
        listed += [r["path"], *(i["file"] for i in r["images"])]
        if not (file := DIST_DIR / r["path"]).exists():
            continue
        if markup := markup_problems(file, pictures=True):
            problems += [f"{slug}: {p}" for p in markup]
            continue
        root = ET.parse(file).getroot()
        problems += [f"{slug}: {p}" for p in order_problems(root, r["category"], r["old_advice"])]
        shown = sorted((f"{KIND}/{e.get('src')}", e.get("alt")) for e in root.iter("img"))
        if shown != sorted((i["file"], i["alt"]) for i in r["images"]):
            problems.append(f"{slug}: pictures or their descriptions differ from the index, run fetch_survival.py: {shown}")
    have = {str(f.relative_to(DIST_DIR)) for f in (DIST_DIR / KIND).rglob("*") if f.is_file()}
    problems += [f"no file for {p}" for p in listed if p not in have] + [f"no row for {p}" for p in sorted(have - set(listed))]
    if len(set(listed)) != len(listed):
        problems.append("a slug is used twice")
    if problems:
        sys.exit(f"FAIL: {KIND}:\n  " + "\n  ".join(problems))
    print(f"{KIND}: {len(rows)} entries, {len(have)} files, all fine")
