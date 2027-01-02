"""Write the short note that goes under a poem, grounded in its Wikipedia article.

The model gets the poem and the article, and must back every fact with an exact
quote. A quote that isn't in the article fails the note. Another family's model
then reads article, poem and note, and lists anything in the note that neither
supports. Nothing is fixed up: a failed note is saved with
its `problems` for a person to read and fix, and stays out of the build. To allow
one, move the problem to `accepted` in the file. `wiki` in `picks.json` names the article,
which may be the collection's or the poet's; without one the note can only be
about the poem's own words.
Prompt: `prompts/poem-note.md`. Out of band, needs the `ko` CLI.

Usage:
    uv run python src/note_poems.py --model <model>
    uv run python src/note_poems.py --recheck --only <slug>   # after an edit by hand
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial

import httpx

from common import ROOT, SOURCES_DIR, write_json
from enrich_books import WIKI_API
from fetch_texts import typeset
from reading import load, text_hash
from reading_tools import FAILURES, ko, prompt_hash, why

PROMPT = ROOT / "prompts" / "poem-note.md"
OUT = SOURCES_DIR / "poem" / "notes.json"
CHECKER = "google:gemini-helium"
CHECK = """Check a short note about a poem before it is printed. You get the poem, a source article (sometimes none) and the note.

List every statement in the note that is wrong, or that neither the poem's own words nor the article supports. Check each name, date, number, count of words or lines, and "never says X". Quote the note's words exactly, and say what is wrong in one short line. Leave out opinions, jokes, common knowledge and plain explanations of a word. An empty list is the usual answer: don't look for something to say."""
CHECKED = {
    "type": "object", "additionalProperties": False, "required": ["unsupported"],
    "properties": {"unsupported": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["words", "why"],
        "properties": {"words": {"type": "string"}, "why": {"type": "string"}},
    }}},
}  # fmt: skip
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["note", "facts"],
    "properties": {
        "note": {"type": ["string", "null"]},
        "facts": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["claim", "quote"],
            "properties": {"claim": {"type": "string"}, "quote": {"type": "string"}},
        }},
    },
}  # fmt: skip


def article(title: str) -> dict:
    params = {"action": "query", "prop": "extracts|info|revisions", "rvprop": "ids", "inprop": "url",
              "explaintext": 1, "redirects": 1, "format": "json", "formatversion": 2, "titles": title}  # fmt: skip
    ua = {"User-Agent": "curios-verifier/1.0 (+https://github.com/khalido/curios)"}
    page = httpx.get(WIKI_API, params=params, headers=ua, timeout=30).raise_for_status().json()["query"]["pages"][0]
    if not page.get("extract"):
        raise ValueError(f"no Wikipedia article called {title!r}")
    return {"url": page["fullurl"], "revision": page["revisions"][0]["revid"], "text": page["extract"]}


NO_SOURCE = "None. Write only about the poem itself."


def quoted(quote: str, text: str) -> bool:
    """Whether the article says this, give or take punctuation."""
    words = re.findall(r"\w+", quote)
    return bool(words) and bool(re.search(r"\W+".join(words), text, re.IGNORECASE))


def check(note: str | None, facts: list[dict], given: str, text: str) -> list[str]:
    problems = [f"quote not in the article: {f['quote']}" for f in facts if not quoted(f["quote"], text)]
    if note:
        found = ko(["llm", "-m", CHECKER, "-s", CHECK, "--schema", json.dumps(CHECKED), "Check the note."], f"{given}\n\n# The note\n\n{note}")
        problems += [f"{u['words']} ({u['why']})" for u in found["unsupported"]]
    return problems


def accepted(problem: str, allowed: list[str]) -> bool:
    """Whether a person has let this through. The checker words its reason differently
    each time, so only the words it quotes from the note are compared."""
    words = problem.split(" (")[0]
    return any(words in a or a.split(" (")[0] in words for a in allowed)


def write(texts: dict[str, str], model: str, done: dict, pick: dict) -> tuple[str, dict | str]:
    """A new note, or with no `model`, the saved one checked again. A failed call returns why."""
    slug = pick["slug"]
    try:
        source = article(pick["wiki"]) if pick.get("wiki") else {"url": None, "revision": None, "text": ""}
        given = f"# The poem\n\n{pick['title']}\n{pick['author']}\n\n{texts[slug]}\n\n# The source article\n\n{source['text'][:80000] or NO_SOURCE}"
        if model:
            out = ko(["llm", "-m", model, "-s", PROMPT.read_text(encoding="utf-8"), "--schema", json.dumps(SCHEMA), "Write the note."], given)
            out["note"] = typeset(out["note"]) if out["note"] else None
            out |= {"model": model, "prompt": prompt_hash(PROMPT)}
        else:
            out = {k: v for k, v in done[slug].items() if k != "problems"}
        problems = [p for p in check(out["note"], out["facts"], given, source["text"]) if not accepted(p, out.get("accepted", []))]
        return slug, out | {"source_url": source["url"], "source_revision": source["revision"], "text": text_hash("poem", slug), "problems": problems}
    except (*FAILURES, httpx.HTTPError) as exc:
        return slug, why(exc)


def main() -> None:
    ap = argparse.ArgumentParser(description="Write grounded notes for poems")
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument("--model", help="any `ko llm` model or tier")
    how.add_argument("--recheck", action="store_true", help="check the saved notes again, after editing one by hand")
    ap.add_argument("--only", nargs="*", help="slugs, done again even if they have a note. Default: with --model, poems with no good note; with --recheck, all")
    args = ap.parse_args()

    picks = load("poem", "picks")
    texts = {r["slug"]: r["text"] for r in load("poem", "texts")}
    done = load("poem", "notes")
    good = {s for s, n in done.items() if n["note"] and not n["problems"]}
    todo = [p for p in picks if (p["slug"] in args.only if args.only else args.recheck or p["slug"] not in good)]
    with ThreadPoolExecutor(20) as pool:
        results = dict(pool.map(partial(write, texts, args.model, done), todo))
    notes = {s: n for s, n in results.items() if not isinstance(n, str)}
    both = done | notes
    write_json(OUT, {p["slug"]: both[p["slug"]] for p in picks if p["slug"] in both})
    for slug in results.keys() - notes.keys():
        print(f"{slug}: call failed, kept what was there: {results[slug]}", file=sys.stderr)
    for slug, n in notes.items():
        for problem in n["problems"]:
            print(f"{slug}: {problem}", file=sys.stderr)
    print(f"{sum(bool(n['note']) and not n['problems'] for n in notes.values())} of {len(todo)} notes passed")


if __name__ == "__main__":
    main()
