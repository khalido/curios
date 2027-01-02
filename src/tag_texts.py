"""Suggest one category and up to three tags for each story and poem.

Jev reads each full text and gives every category and tag in
`decisions/reading-tags.json` a probability. All of them are stored in
`sources/<kind>/tags.json`, so the cutoff can move without asking again.
`pick_tags` in `reading.py` is the one place that turns probabilities into tags. A `category`
or `tags` set by hand in `picks.json` wins over the suggestion.

Slugs already judged with the current questions are skipped. Out of band, needs
the `ko` CLI; run `fetch_texts.py` first.

Usage:
    uv run python src/tag_texts.py
    uv run python src/tag_texts.py --report
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from common import SOURCES_DIR, write_json
from reading import CONFIG, KINDS, load, pick_category, pick_tags, text_hash
from reading_tools import FAILURES, ko, plain, why


def _options(options: dict[str, str]) -> str:
    if bad := [k for k, v in options.items() if "," in v]:
        sys.exit(f"ko can't take a comma inside a meaning: {bad}")
    return ",".join(f"{k}={v}" for k, v in options.items())


def tag_options(kind: str) -> dict[str, str]:
    skip = CONFIG["skip_for"].get(kind, [])
    return {t: meaning for t, meaning in CONFIG["tags"]["options"].items() if t not in skip}


def asked(kind: str) -> dict[str, str]:
    """A hash of each question, kept apart so a new tag doesn't re-roll the categories."""
    questions = {"category": CONFIG["category"][kind], "tags": [CONFIG["tags"]["question"], tag_options(kind)]}
    return {part: hashlib.sha256(json.dumps(q, sort_keys=True).encode()).hexdigest()[:12] for part, q in questions.items()}


def close_call(judged: dict) -> bool:
    """The top two categories are near enough that a second run could swap them."""
    first, second = sorted(judged["category"].values(), reverse=True)[:2]
    return first - second < CONFIG["close_call_under"]


def judge(job: tuple[str, str, dict]) -> tuple[str, dict | str]:
    """Ask only the questions that are new since this piece was last judged, or all if its text changed."""
    kind, slug, had = job
    now, text = asked(kind), plain(kind, slug)
    before = had.get("asked", {}) if had.get("text") == text_hash(kind, slug) else {}
    category = CONFIG["category"][kind]
    questions = {
        "category": [category["question"], "--json", "--choice", _options(category["options"])],
        "tags": [CONFIG["tags"]["question"], "--json", "--tags", _options(tag_options(kind))],
    }
    out = {k: had[k] for k in ("category", "tags", "model") if k in had}
    try:
        for part, args in questions.items():
            if before.get(part) != now[part]:
                answer = ko(["decide", *args], text)
                out |= {part: {k: round(v, 2) for k, v in answer["probabilities"].items()}, "model": answer["model"]}
        return slug, out | {"asked": now, "text": text_hash(kind, slug)}
    except FAILURES as exc:
        return slug, why(exc)


def main() -> None:
    ap = argparse.ArgumentParser(description="Suggest categories and tags")
    ap.add_argument("--only", choices=KINDS)
    ap.add_argument("--report", action="store_true", help="only print the report")
    args = ap.parse_args()

    for kind in [args.only] if args.only else KINDS:
        path = SOURCES_DIR / kind / "tags.json"
        done = load(kind, "tags")
        picks = load(kind, "picks")
        slugs = [p["slug"] for p in picks]
        if not args.report:
            now = asked(kind)
            todo = [(kind, s, done.get(s, {})) for s in slugs if (done.get(s, {}).get("asked"), done.get(s, {}).get("text")) != (now, text_hash(kind, s))]
            with ThreadPoolExecutor(12) as pool:
                for slug, result in pool.map(judge, todo):
                    if isinstance(result, str):
                        print(f"NOT TAGGED {slug}: {result}", file=sys.stderr)
                    else:
                        done[slug] = result
            write_json(path, {s: done[s] for s in sorted(done) if s in slugs})
        category = {p["slug"]: pick_category(p, done[p["slug"]]) for p in picks if p["slug"] in done}
        tags = {p["slug"]: pick_tags(p, done[p["slug"]], category[p["slug"]]) for p in picks if p["slug"] in done}
        print(f"\n{kind}: {len(category)} of {len(slugs)} tagged")
        print("  categories", dict(Counter(category.values()).most_common()))
        print("  tags", dict(Counter(t for ts in tags.values() for t in ts).most_common()))
        print("  close call, set one by hand", [p["slug"] for p in picks if p["slug"] in done and "category" not in p and close_call(done[p["slug"]])])
        print("  no tag", [s for s, ts in tags.items() if not ts])


if __name__ == "__main__":
    main()
