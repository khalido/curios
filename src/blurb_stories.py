"""Write the short blurb printed before each story, and check it gives nothing away.

The model reads the whole story, so it knows what not to tell. Jev then reads
the story with the blurb and answers two questions: does it spoil the story, and
is everything in it true? A blurb that fails is saved with its `problems` and
printed, never fixed up: rerun it, or read it and, if it's fine after all, move
the problem to `accepted` in the file.
Prompt: `prompts/story-blurb.md`. Out of band, needs the `ko` CLI.

Results go to `sources/story/blurbs.json`, keyed by slug. Slugs that have a
clean blurb are skipped, so a rerun only does new and failed ones.

Usage:
    uv run python src/blurb_stories.py --model <model>
    uv run python src/blurb_stories.py --model <model> --only the-bet --out /tmp/try.json
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from common import ROOT, SOURCES_DIR, write_json
from reading import load, text_hash
from reading_tools import FAILURES, ko, plain, prompt_hash, why

PROMPT = ROOT / "prompts" / "story-blurb.md"
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["blurb"], "properties": {"blurb": {"type": "string"}}}
WORDS = range(15, 61)
BANNED = re.compile(r"\b(discover|delve|gripping|chilling|hilarious|heartwarming|unforgettable|timeless|classic|masterpiece|twist|dark secret|little do(es)?|must confront|a world where|not (all|everything|what|as) (is|it) seems?)\b|!$", re.IGNORECASE)
SPOILS = "Does the blurb give away the ending of the story, or something the story keeps hidden until late on?"
TRUE = "Is everything the blurb says true in the story?"
SPOILS_AT, TRUE_BELOW = 0.5, 0.5


def check(blurb: str, title: str, text: str) -> tuple[dict, list[str]]:
    asked = f"# The blurb\n\n{blurb}\n\n# The story: {title}\n\n{text}"
    jev = {k: round(ko(["decide", q, "--json"], asked)["answer"], 2) for k, q in (("spoils", SPOILS), ("true", TRUE))}
    problems = []
    if len(blurb.split()) not in WORDS:
        problems.append(f"{len(blurb.split())} words")
    if found := BANNED.search(blurb):
        problems.append(f"banned: {found[0]!r}")
    if jev["spoils"] >= SPOILS_AT:
        problems.append(f"may give it away ({jev['spoils']})")
    if jev["true"] < TRUE_BELOW:
        problems.append(f"may not be true ({jev['true']})")
    return jev, problems


def write(model: str, pick: dict) -> tuple[str, dict | str]:
    slug = pick["slug"]
    text = plain("story", slug)
    try:
        blurb = ko(["llm", "-m", model, "-s", PROMPT.read_text(encoding="utf-8"), "--schema", json.dumps(SCHEMA), f"Write the blurb for “{pick['title']}”."], text)["blurb"].strip()
        jev, problems = check(blurb, pick["title"], text)
    except FAILURES as exc:
        return slug, why(exc)
    return slug, {"blurb": blurb, "jev": jev, "problems": problems, "model": model, "prompt": prompt_hash(PROMPT), "text": text_hash("story", slug)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Write checked blurbs for the stories")
    ap.add_argument("--out", type=Path, default=SOURCES_DIR / "story" / "blurbs.json")
    ap.add_argument("--model", required=True, help="any `ko llm` model or tier")
    ap.add_argument("--only", nargs="*", help="slugs, done again even if they have a blurb")
    args = ap.parse_args()

    picks = load("story", "picks")
    done = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    todo = [p for p in picks if (p["slug"] in args.only if args.only else not done.get(p["slug"], {}).get("blurb") or done[p["slug"]].get("problems"))]
    failed = {}
    with ThreadPoolExecutor(12) as pool:
        for slug, result in pool.map(partial(write, args.model), todo):
            (failed if isinstance(result, str) else done)[slug] = result
    slugs = {p["slug"] for p in picks}
    write_json(args.out, {s: done[s] for s in sorted(done) if s in slugs})
    for slug, reason in failed.items():
        print(f"{slug}: call failed, kept what was there: {reason}", file=sys.stderr)
    written = [p["slug"] for p in todo if p["slug"] not in failed]
    for slug in written:
        for problem in done[slug]["problems"]:
            print(f"{slug}: {problem}", file=sys.stderr)
    print(f"{len(written)} of {len(todo)} written, {sum(not done[s]['problems'] for s in written)} passed")


if __name__ == "__main__":
    main()
