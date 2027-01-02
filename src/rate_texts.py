"""Rate fetched stories and poems for a 10-to-80 family, reading each in full.

Two different models look at every text: a language model fills in the rating
card (`prompts/reading-rating.md`) and Jev answers three yes/no questions with
probabilities (`decisions/reading.json`). Where they disagree, the report says
so and a person decides. Out of band, needs the `ko` CLI; run `fetch_texts.py`
first.

`judge.py` isn't used because it judges short fields of built datasets in
batches; here each text is up to 16,000 words and gets its own call.

Results go to `sources/<kind>/ratings.json`, keyed by slug. A rerun only does new
ones and those whose text has changed. To overrule a rating, set it in `picks.json`. A failed call is left unrated and
listed, never guessed.

Usage:
    uv run python src/rate_texts.py
    uv run python src/rate_texts.py --only poem --force
    uv run python src/rate_texts.py --report
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from common import ROOT, SOURCES_DIR, write_json
from reading import KINDS, load, text_hash
from reading_tools import FAILURES, ko, plain, why

MODEL = "google:gemini-helium"
PROMPT = ROOT / "prompts" / "reading-rating.md"
QUESTIONS = json.loads((ROOT / "decisions" / "reading.json").read_text(encoding="utf-8"))
STRINGS = {"type": "array", "items": {"type": "string"}}
CARD = {
    "rating": {"type": "string", "enum": ["kids", "family", "mature"]},
    "age_from": {"type": "integer"},
    "reading": {"type": "string", "enum": ["easy", "medium", "hard"]},
    "scary": {"type": "integer"},
    "death": {"type": "string", "enum": ["none", "mentioned", "happens"]},
    "content_notes": STRINGS,
    "slurs": STRINGS,
    "stereotypes": STRINGS,
    "hook": {"type": "string"},
}
SCHEMA = {"type": "object", "additionalProperties": False, "required": list(CARD), "properties": CARD}


def rate(job: tuple[str, str]) -> tuple[str, dict | str]:
    kind, slug = job
    text = plain(kind, slug)
    try:
        card = ko(["llm", "-m", MODEL, "-s", PROMPT.read_text(encoding="utf-8"), "--schema", json.dumps(SCHEMA), "Rate this."], text)
        jev = {q["id"]: round(ko(["decide", q["question"], "--json"], text)["answer"], 2) for q in QUESTIONS["questions"]}
    except FAILURES as exc:
        return slug, why(exc)
    # A quoted slur should be in the text. One that isn't was made up, or bleeped: a person looks.
    flat = " ".join(text.split()).lower()
    said = {s: " ".join(s.split()).lower() in flat for s in card["slurs"]}
    card["slurs"] = [s for s, found in said.items() if found]
    lost = [s for s, found in said.items() if not found]
    return slug, {k: card[k] for k in CARD} | ({"slurs_not_found": lost} if lost else {}) | {"jev": jev, "model": MODEL, "text": text_hash(kind, slug)}


def doubts(r: dict) -> list[str]:
    """Reasons a person should look before this goes to a 10-year-old."""
    limit = {q["id"]: q.get("flag_at_or_above", q.get("flag_below")) for q in QUESTIONS["questions"]}
    out = []
    if r["rating"] == "mature":
        out.append("mature: " + ", ".join(r["content_notes"]))
    if r["slurs"]:
        out.append("slur: " + ", ".join(r["slurs"]))
    if r.get("slurs_not_found"):
        out.append("slur not found in the text: " + ", ".join(r["slurs_not_found"]))
    if r["stereotypes"]:
        out.append("stereotype: " + ", ".join(r["stereotypes"]))
    elif not r["slurs"] and r["jev"]["insulting"] >= limit["insulting"]:
        out.append(f"Jev says insulting ({r['jev']['insulting']}), card lists nothing")
    if r["jev"]["frightening"] >= limit["frightening"] and r["scary"] <= 2:
        out.append(f"Jev says frightening ({r['jev']['frightening']}), card says scary={r['scary']}")
    if r["jev"]["ten_can_follow"] < limit["ten_can_follow"] and r["age_from"] <= 10:
        out.append(f"Jev doubts a 10-year-old can follow ({r['jev']['ten_can_follow']}), card says {r['age_from']}+")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Rate fetched stories and poems")
    ap.add_argument("--only", choices=KINDS)
    ap.add_argument("--force", action="store_true", help="rate again even if already rated")
    ap.add_argument("--report", action="store_true", help="only print the report")
    args = ap.parse_args()

    for kind in [args.only] if args.only else KINDS:
        path = SOURCES_DIR / kind / "ratings.json"
        ratings = load(kind, "ratings")
        slugs = [p["slug"] for p in load(kind, "picks")]
        if not args.report:
            todo = [(kind, s) for s in slugs if args.force or ratings.get(s, {}).get("text") != text_hash(kind, s)]
            with ThreadPoolExecutor(12) as pool:
                for slug, result in pool.map(rate, todo):
                    if isinstance(result, str):
                        print(f"UNRATED {slug}: {result}", file=sys.stderr)
                    else:
                        ratings[slug] = result
            write_json(path, {s: ratings[s] for s in sorted(ratings) if s in slugs})
        print(f"\n{kind}: {sum(s in ratings for s in slugs)} of {len(slugs)} rated")
        for s in slugs:
            if s in ratings and (why := doubts(ratings[s])):
                print(f"  {s}: {'; '.join(why)}")


if __name__ == "__main__":
    main()
