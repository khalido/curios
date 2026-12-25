# Book quotes / "guess the book" — design note

> **Status: v1 shipped (25 Dec 2026).** `dist/book-quotes.json` now ships 101 verbatim public-domain quotes across 13 Gutenberg books (`sources/book/wodehouse.jsonl`, `sources/book/classics.jsonl`, `sources/book/sources.json`, `src/fetch_gutenberg.py`). Original design notes preserved below.

## idea

A `book` dataset of interesting, family-friendly quotes from books — and a
consumer game, "guess the book": show the quote as a clue, reveal the
title/author. The game is purely a consumer framing; it needs no new data
shape. The quote is the clue, `title`/`author` is the answer — same
question/answer split the puzzles already use.

## fit with what exists

- It's the planned **`book`** flat type (`quote, author, title, rating, source`)
  — same machinery as tv/comic/puzzle, one `sources/book/*.jsonl` snapshot per
  source, picked up automatically by `flat.py`.
- Pairs with the existing `enrich_books.py` → `dist/books.json` (Open Library
  covers/blurbs, keyed by title): a guess-the-book consumer can reveal the
  **cover** after a guess, for free, via the enrichment already built.
- Reuse the puzzle conventions where useful: optional `difficulty` (a famous
  opening line is `easy` to guess, a deep cut is `hard`) and `tags`
  (e.g. `["opening-line"]`). Keep `book` minimal until a need is real.

## licensing — decides the approach

Facts of authorship aside, the quote *text* is what matters here.

- **Public-domain classics** (Shakespeare, Austen, Dickens, Carroll, Twain,
  Stevenson; poetry — Dickinson, Frost, Blake, Whitman): the text itself is
  public domain. Redistribute freely, `source: "gutenberg"`. **This is v1.**
- **Wikiquote**: well-curated and broad, but CC-BY-SA (viral share-alike) — it
  would force the dataset under that license. Use only as a *pointer* to which
  lines are notable, not as a bulk feed.
- **Modern in-copyright books**: short-excerpt fair use only; riskier. Out of v1.

## getting the text

Fetching is solved. **Gutendex** (gutendex.com) is a no-key JSON API over the
Project Gutenberg catalog (ids, metadata, plain-text links). Libraries:
`py-gutenberg`, `gutenfetchen`. A small `src/fetch_gutenberg.py` over Gutendex
with `urllib` fits the existing one-off-scraper pattern; no heavy dep needed.

## source registry

Hand-curating sources is itself worth structuring. Proposed file:
**`sources/book/sources.json`** (not `books.json` — that name is taken by the
enrichment output). It is a research inbox: as a source is found it lands as a
`candidate`; a human flips it to `approved`; a scraper turns approved entries
into `sources/book/<name>.jsonl`; the build reads those.

Each entry records *what it is* and *how to ingest it* — `type` + `method`
encode the recipe:

```jsonc
{
  "name": "abr-100-first-lines",
  "type": "opening-lines",          // recipe: fetch list, map each line to its PD book
  "method": "fetch+parse",
  "url": "https://americanbookreview.org/archives-100-first-lines/",
  "license": "lines public-domain (list is just a pointer)",
  "audience": "family",
  "status": "candidate",            // candidate -> approved -> ingested | rejected
  "yield_est": 100,
  "notes": "Iconic openers — great guess-the-book clues, mostly easy.",
  "added": "2026-06-29"
}
```

`type` values, each implying one ingestion path: `opening-lines`,
`gutenberg-fulltext`, `quote-list-webpage`, `wikiquote`, `manual`. The same
registry pattern could later serve other types (`sources/<type>/sources.json`).

## picking interesting quotes

Three approaches, combinable:

1. **Hand-pick** — the curator has read these; highest quality, low volume.
2. **LLM-proposes → human-curates** (recommended) — fetch the real text, have a
   cheap model draft ~10 candidates against a rubric, curator keeps/cuts/swaps.
   Scales without losing the curator's taste as the filter.
3. **Opening-lines seed** — the "100 best first lines" lists (American Book
   Review, BBC, Penguin) give ~100–150 high-quality clues with **no LLM and no
   cost**; take the line text from the public-domain source.

Rubric for a good clue: **self-contained** (no dangling "he/she/it"),
**evocative or witty**, **family-safe**, ideally **doesn't hand you the title**.
Vary difficulty so it plays as a game.

## the LLM step (cheap)

`ko llm` is the mechanism: stdin is the text, prompt is the instruction, `-s`
sets a system rubric, `-m` picks the model. Example:

```bash
ko fetch "https://gutenberg.org/cache/epub/1342/pg1342.txt" \
  | ko llm -m google:gemini-flash-lite-latest \
      -s "You pick quotable passages for a kids' guess-the-book game." \
      "Return 10 self-contained, family-safe, evocative quotes as JSONL: \
       {quote,title,author,why,difficulty}. No spoilers; keep the title out of the quote."
```

Cost is negligible: a whole novel is ~150k tokens, so one full pass on a
flash-lite tier is **about a cent or two per book** — ~$1 for 50 books. Poetry
is far less; opening-lines need no LLM at all. The model only ever *proposes*;
the human is the quality gate, so a dull suggestion costs a glance. Chunking /
pre-filtering only matters at hundreds of books, which this isn't.

## pilot

~12 family-friendly public-domain classics × 3–5 quotes (≈ 50), method 2 with
the curator approving, plus the ~100 opening-lines seed. Tag with `difficulty`
and `author`/`title`. Proves the `book` pipeline and the guess-the-book framing
end to end, then scale.

## source shortlist (scouted 2026-06-29, via `ko exa`)

- **American Book Review – 100 Best First Lines** + BBC/Penguin opener lists —
  opening-lines seed, public-domain text.
- **P.G. Wodehouse (pre-1928 Jeeves, Psmith, and Blandings books on Project Gutenberg)** —
  high quote density, dry humour, family-friendly, public domain. Cheap pass: fetch plain text via Gutendex/Gutenberg, extract candidates with Gemini Helium or `ko llm` (`flash-lite`), then gate with Jev (`ko decide`).
- **Gutendex / Project Gutenberg** — full texts of PD classics for extraction.
- **Wikiquote** — hint source only (CC-BY-SA).
