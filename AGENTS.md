# curios — agent guide

**Start with [`docs/handover.md`](docs/handover.md):** who uses this data (mostly chota's printed sheets), and what to work on now.

A curated library of content datasets for dashboards, kiosks, and daily briefs. Each dataset is a plain JSON file in `dist/` — anyone can grab one and wire it in. No accounts, no API.

Twelve datasets are built today: `clock`, `on-this-day`, `tv`, `book`, `comic`, `puzzle`, `fact`, `idea`, `story`, `poem`, `classic-puzzle`, and `survival`. Only `movie` is still unsourced. The clock dataset is the original and most mature.

## the datasets

| Dataset | Output | Shape | State |
| --- | --- | --- | --- |
| clock | `dist/clock-quotes.json` | `{ "HH:MM": [entry] }` | 4,685 quotes, 100% minute coverage (1,440/1,440), 0 `unrated` (`family: 3,685`, `kids: 991`, `mature: 9`) |
| on-this-day | `dist/on-this-day.json` | `{ "MM-DD": [entry] }` | 732 events, 100% calendar coverage (366/366 incl. `02-29`), all ≤140 chars |
| tv | `dist/tv-quotes.json` | `[entry]` flat array | 89 quotes (Bluey) |
| comic | `dist/comic-quotes.json` | `[entry]` flat array | 122 quotes (Calvin and Hobbes) |
| movie | `dist/movie-quotes.json` | `[entry]` flat array | no sources yet |
| book | `dist/book-quotes.json` | `[entry]` flat array | 101 verbatim PD quotes (49 pre-1928 Wodehouse + 52 classics) |
| puzzle | `dist/puzzles.json` | `[entry]` flat array | 164 entries (51 Gutenberg + 88 classics + 25 Fermi; 6 categories, all with Socratic `hint`, `answer`, `source_url`) |
| fact | `dist/facts.json` | `[entry]` flat array | 152 entries across 10 topics, all ≤140 chars with verified `source_url` |
| idea | `dist/ideas.json` | `[entry]` flat array | 90 foundational polymath ideas (`math`, `physics`, `computing`, `systems`, `biology`, `economics`), all ≤140-char `summary` + `shows_up_in`, `socratic_prompt`, `try_it`, and verified explainer `source_url` |
| story | `dist/stories.json` + `dist/story/*.xhtml` | `[entry]` index, one XHTML file per story | 169 short stories with full text, a blurb, age and content notes; 5 in our own translation |
| poem | `dist/poems.json` + `dist/poem/*.xhtml` | `[entry]` index, one XHTML file per poem | 139 poems with full text, each with a short note to print after it |
| classic-puzzle | `dist/classic-puzzles.json` + `dist/classic-puzzle/` | `[entry]` index, question and answer XHTML, pictures | 30 Dudeney puzzles with their pictures, a hint and the answer |
| survival | `dist/survival.json` + `dist/survival/` | `[entry]` index, one XHTML card per skill, pictures | 10 old survival skills beside what we'd do now |

`book` is general, non-time-keyed book quotes — distinct from `clock`, which is literary quotes that happen to mention a time. `dist/books.json` is separate again: Open Library *metadata* enriching the clock dataset, not a quote set.

## layout

All Python lives in `src/` — the build pipeline, the enrichment script, and
the one-off scrapers. `sources/` is pure data: committed upstream snapshots.

```
src/
  build.py        runner — builds every dataset, or one via --only
  clock.py        the clock pipeline (minute-keyed, its own shape)
  on_this_day.py  the on-this-day pipeline (calendar-keyed MM-DD → [entries])
  flat.py         the flat-array pipeline (tv, comic, movie, book, puzzle, fact, idea)
  reading.py      the stories and poems pipeline (index + one XHTML file per piece)
  classic_puzzles.py the classic-puzzle pipeline (index + question, answer and pictures)
  survival.py     the survival pipeline (index + one card per skill, and pictures)
  common.py       shared helpers — clean_text, ratings, write_json, paths
  enrich_books.py Open Library + Wikipedia enrichment for the clock dataset (`dist/books.json`)
  enrich_authors.py Open Library + Wikipedia enrichment for clock authors (`dist/authors.json`)
  judge.py        Jev decision-model triage wrapper around `ko decide`
  check_urls.py   out-of-band HTTP link checker for `dist/*.json`
  fetch_texts.py  fetches the picked short stories and poems as clean XHTML (out of band)
  reading_tools.py what the next four scripts share: the `ko` call, prompt hashes, plain text
  rate_texts.py   rates them for age and content with two models via `ko` (out of band)
  tag_texts.py    suggests a category and up to three tags for each, with Jev (out of band)
  blurb_stories.py writes the short blurb printed before a story, checked for spoilers (out of band)
  note_poems.py   writes the short note printed after a poem, checked against its source (out of band)
  translations.py lists our own translations and flags stale ones
  fetch_classic_puzzles.py cuts old puzzle books' words from Gutenberg and pictures from page scans (out of band)
  check_classic_puzzles.py solves them again, to check the book's answers (out of band)
  fetch_survival.py cuts old survival advice from Gutenberg and renders our drawings (out of band)
  reading.css     styles for the fragments, for whoever builds the book
  wayback.py      scraper helper — fetch a page via the Wayback Machine
  fetch_*.py      one-off scrapers (fetch_bluey, fetch_calvin_hobbes, fetch_on_this_day, fetch_gutenberg, ...) —
                  each fetches + parses a source into a sources/<type>/
                  snapshot. Not part of the build; kept so the scrape repeats.
sources/
  clock/          johannesne.csv, scifi-fantasy.csv, curios-gaps.jsonl,
                  ratings.json, books_overrides.json, guardian-2011.csv, urdu.jsonl
  on-this-day/    wikipedia.jsonl (366/366 days, 2 curated milestones/day)
  tv/             bluey.jsonl
  book/           sources.json, wodehouse.jsonl, classics.jsonl
  comic/          calvin-hobbes.jsonl
  puzzle/         one file per canonical category + fermi.jsonl
  fact/           one file per canonical topic (space, animals, ocean, body,
                  science, inventions, history, words, australia, ai)
  story/, poem/   picks.json (by hand), text/*.xhtml + texts.json, ratings.json, tags.json, blurbs.json / notes.json (docs/reading.md)
                  story/<author>/ holds the originals beside our translations
  classic-puzzle/ picks.json (by hand), texts.json, text/ (docs/classic-puzzles.md)
  survival/       picks.json, cards/ and drawings/ (by hand), texts.json, old/, images/ (docs/survival.md)
  idea/           one file per domain (math, physics, computing, systems, biology, economics)
                  (movie/ gets created when first sourced)
decisions/        Jev question configs (`<type>.json`) and stored probability logs (`<type>-judgments.jsonl`)
prompts/          checked-in generation prompts (`book-popover.md`, `author-popover.md`, `on-this-day.md`, `puzzle-hint.md`, `idea.md`, `reading-rating.md`, `story-blurb.md`, `poem-note.md`, `translate.md`, `translate-urdu.md`, `translate-japanese.md`)
web/              zero-build static viewer (`index.html`), deployed to GitHub Pages with `dist/`
.github/workflows/ verify.yml (build verify + determinism + monthly link check; no ruff on GH), pages.yml (GH Pages deploy)
dist/             all outputs, plus a README.md documenting each file's schema
docs/             internal design notes, not user-facing
```

`src/` is a flat layout, not a package. Python puts a script's own directory on `sys.path`, so any `src/` module imports its siblings directly — `build.py` does `import clock, flat, common`, and a scraper does `from common import SOURCES_DIR` / `from wayback import fetch_via_wayback`. No packaging needed.

## the schemas

Every entry, every dataset, carries `rating`, `lang`, `source`. Quote datasets (clock/tv/comic/movie/book) also share `quote`.

`rating` is an ordered audience scale — `kids` < `family` < `mature` — plus an off-scale `unrated` (not yet graded; not a danger signal). `kids` is young children, `family` is mixed-age/general/teen (~PG-13), `mature` is adults-only. `RATING_ORDER` in `common.py` is the canonical order; consumers filter by dropping `mature` or allowlisting the low tiers.

**clock** — minute-keyed. `before + time_phrase + after` reconstructs `quote` for highlighted rendering; `before`/`after` are `null` when the time phrase couldn't be located. The upstream `nsfw` column maps in: `sfw→family`, `unknown→unrated`, explicit `nsfw` is dropped at build.

```json
{ "quote": "...", "before": "It was ", "time_phrase": "half-past five",
  "after": " before...", "title": "...", "author": "...",
  "rating": "family", "lang": "en", "source": "johannesne" }
```

**tv** — flat. Required: `quote`, `speaker`, `show`, `rating`, `source`. Optional extras pass through untouched (`season`, `episode_title`, `tags`, `source_url`).

```json
{ "quote": "...", "speaker": "Chilli", "show": "Bluey", "season": 2,
  "episode_title": "Sleepytime", "tags": ["family"], "rating": "kids",
  "lang": "en", "source": "bluey-cubbyathome", "source_url": "https://..." }
```

**comic** — flat. Required: `quote`, `comic`, `rating`, `source`. `speaker` is optional — comic entries are often multi-speaker exchanges, with the speaker labels inline in `quote` (newline-separated); single-speaker quotes set `speaker`. `date` (the strip's publication date, ISO) and `tags` pass through.

```json
{ "quote": "Hobbes: Whatcha doin'?\nCalvin: I'm writing my autobiography.",
  "speaker": null, "comic": "Calvin and Hobbes", "date": "1987-01-05",
  "tags": ["art"], "rating": "family", "lang": "en",
  "source": "calvin-hobbes-tvtropes", "source_url": "https://..." }
```

**movie / book** — flat, same machinery. movie requires `quote, speaker, movie, rating, source`; book requires `quote, author, title, rating, source`.

**on-this-day** — calendar-keyed (`MM-DD → [entries]`, all 366 days including `02-29`). Required: `year` (int), `event` (`max_length: 200`, `receipt_limit: 140`), `category` (`space, science, inventions, exploration, nature, culture, history, australia`), `rating`, `lang`, `source`, `source_url`. Entries within each day are sorted chronologically by `year`.

**puzzle / fact / idea** — flat, same machinery. puzzle requires `question, category, difficulty, rating, source, source_url` (`hint`, `answer`, and `tags` optional — all 164 current entries ship both a Socratic `hint` and an `answer`; `max_length: 600`, `receipt_limit: 320`). `category` is one of six canonical buckets (`logic, math, science, spatial, riddle, wordplay`); the finer label goes in `tags`. `difficulty` is `easy`/`medium`/`hard` (`DIFFICULTY_ORDER` in `common.py`) — orthogonal to `rating`. fact requires `fact, category, rating, source, source_url` (`category` validated against `FACT_CATEGORIES`; `max_length: 200`, `receipt_limit: 140`). idea requires `name, summary, shows_up_in, socratic_prompt, explainer_title, explainer_type, category, difficulty, rating, source, source_url` (`try_it` optional; `category` validated against `IDEA_CATEGORIES`; `explainer_type` in `interactive|video|article`; `max_length: 200`, `receipt_limit: 140`).

**story / poem** — a flat index, with the text in one XHTML file per piece at `path`. Required fields are `KINDS` in `reading.py`. Stories carry a `blurb` to print before them, poems their plain `text`, `lines` and, where there is a good one, a `note` to print after. Slugs are permanent. See [`docs/reading.md`](docs/reading.md).

**classic-puzzle** — a flat index, with the question at `path`, the answer at `answer_path` and the pictures in `images`. Fields are `FIELDS` in `classic_puzzles.py`. See [`docs/classic-puzzles.md`](docs/classic-puzzles.md).

**survival** — a flat index, with a finished card at `path`: our words and the old page, already in a safe order. Never split a card up. Fields are `FIELDS` in `survival.py`. See [`docs/survival.md`](docs/survival.md).

Entries are flat — no `{meta, payload}` envelope. The shared fields and type-specific fields sit at the same level, which keeps parsing trivial on constrained consumers (Pi Pico etc.); the envelope's only real win — a uniform `type` discriminator — is moot when each `dist/` file is type-homogeneous. Per-type config (required fields, primary text field, output filename, sort key) is the `TYPES` dict in `flat.py`. The full per-file schema with examples is [`dist/README.md`](dist/README.md) — keep that in sync when a schema changes.

## build commands

```bash
uv sync                                    # first-time setup
uv run python src/build.py                 # build every dataset
uv run python src/build.py --only tv       # build one dataset
uv run python src/build.py --no-fetch      # use committed clock sources/
uv run python src/build.py --verify        # sanity-check the outputs
```

Only the clock build fetches from the network (its two upstream CSVs). Flat datasets only ever read committed `sources/<type>/*.jsonl` snapshots — scraping happens out of band (see below). The build is deterministic: a no-source-changed run produces a byte-identical diff. Every output is sorted.

`dist/stats.json` aggregates per-dataset counts. An `--only` build merges into the existing file rather than dropping the other datasets' stats.

`dist/index.json` is the consumer-facing catalog — per-dataset filename, fetch URL, shape, required fields, count, rating breakdown, plus a top-level `schema_version`. Built by `build_index()` in `build.py` from the merged stats and whichever outputs exist in `dist/`, so it reflects the full set even under `--only`. Per-dataset blurb + shape live in the `CATALOG` dict; filenames / required-fields / text come from each pipeline's own config (`clock.REQUIRED`/`clock.TEXT_FIELD`, `flat.TYPES`) — one source of truth. Bump `schema_version` when an entry schema changes.

## enrichment commands

```bash
uv run python src/enrich_books.py            # fetch missing books from Open Library
uv run python src/enrich_books.py --overrides --wiki-top 300
uv run python src/enrich_authors.py --top 300
```

`enrich_books.py` walks `dist/clock-quotes.json`, applies `sources/clock/books_overrides.json`, fetches Open Library + Wikipedia metadata, and writes `dist/books.json` (sorted, preserving `blurb`/`tidbit`). `enrich_authors.py` mirrors it for `dist/authors.json` (keyed by author name). Both are idempotent; misses go to `dist/books_misses.txt` (gitignored). Design notes: [`docs/enrichment.md`](docs/enrichment.md).

## adding a source

**A new clock source** (a CSV in the literary-clock shape): add it to the `SOURCES` dict in `src/clock.py`. See [`docs/build-notes.md`](docs/build-notes.md#adding-a-new-source).

**A new flat source** (tv/comic/movie/book/puzzle/fact, usually a scrape): write a one-off scraper at `src/fetch_<name>.py` that fetches, parses, and writes a `sources/<type>/<name>.jsonl` snapshot (derive the path from `common.SOURCES_DIR`). The build picks up every `*.jsonl` in the type's folder automatically — no code change in `flat.py`. The scraper and its snapshot are a pair: the snapshot is what the build reads and what's committed; the scraper is kept only so the scrape is reproducible.

Scrapers may use dependencies the build can't — they live in the `scrape` dependency-group (`beautifulsoup4`, `lxml`). Install and run with `uv run --group scrape python src/fetch_<name>.py`. Use BeautifulSoup for HTML parsing; these are one-off jobs where ergonomics beat speed. If a site blocks bots (TVTropes is behind a Cloudflare challenge), fetch the page through the Wayback Machine with `fetch_via_wayback()` from `wayback.py` — `src/fetch_calvin_hobbes.py` shows the pattern.

## conventions

- The build core (`build.py`, `clock.py`, `on_this_day.py`, `flat.py`, `reading.py`, `classic_puzzles.py`, `survival.py`, `common.py`) is stdlib-only — it reads committed snapshots, never the network for flat or calendar datasets. The clock fetch uses `urllib`. Scrapers and `enrich_books.py` may take deps; add via `uv add` (`--group scrape` for scrapers).
- Out-of-band curation and judging can use the local `ko` CLI (`ko fetch`, `ko llm`, `ko decide`). Keep `ko` calls out of the build core.
- Snapshots in `sources/` are committed so the build reproduces offline.
- Outputs stay deterministic and sorted.
- One output format per dataset: JSON. (No jsonl/csv — a `--csv` flag is a one-function add if a consumer ever needs it.)
- README is for users — short, direct, no internal narration. Internal design goes in `docs/`.
- Voice for prose in this repo: short paragraphs, lowercase `##` headings, concrete > abstract, no buzzwords or marketing exclamation marks. Land the take in one sentence, hedges in one sentence, not a paragraph.

## backlog

Active priorities live in [`docs/handover.md`](docs/handover.md) — check there first. Longer-term items, parked until active work is done:

1. **Book quotes ("guess the book").** Public-domain classics via Gutendex (including pre-1928 P.G. Wodehouse Jeeves/Psmith/Blandings books — cheap via Helium/`ko llm` + Jev), a `sources/book/sources.json` registry, and an LLM-proposes / human-curates flow. Design note: [`docs/book-quotes.md`](docs/book-quotes.md).
2. **More tv/comic/movie sources.** Each new source is one scraper + one snapshot. Bluey and Calvin and Hobbes are enough for now; add more kids' shows or movie quotes when chota's rotation feels thin.
3. **Expand `books.json` blurb tail.** All 1,192 clock authors (100% of quotes) are in `authors.json` (`734` blurbs, `399` tidbits); `books.json` has `1,496` books (`218` blurbs, `56` tidbits). Run `--wiki-top 800` + Helium + Jev whenever you want deeper book-level blurb coverage.
4. **Episode numbers for tv.** The Bluey source gives season + episode title but no `SxEy` number. A small title→number map would let tv entries carry a proper `episode` field.

Don't bake selection (by-minute / by-day) into any dataset — that's a consumer concern.

## related references

- [`docs/handover.md`](docs/handover.md) — current priorities, consumer context (`chota`), and acceptance criteria.
- [`docs/sources.md`](docs/sources.md) — clock-source provenance, evaluated-and-rejected list, future candidates.
- [`docs/build-notes.md`](docs/build-notes.md) — pipeline internals, how to add a source.
- [`docs/enrichment.md`](docs/enrichment.md) — Open Library book enrichment, design decisions.
- [`docs/themed-quotes.md`](docs/themed-quotes.md) — original design draft for the non-clock datasets; mostly superseded now that the flat pipeline is built.
- [`docs/book-quotes.md`](docs/book-quotes.md) — "guess the book" book-quotes design note (ideation/parked): public-domain sourcing, the `sources/book/sources.json` registry, and the cheap LLM-proposes-human-curates workflow.
- [`docs/curating.md`](docs/curating.md) — how we choose: ten old sources, pick one, add a blurb or a modern version. Read it before sourcing anything new.
- [`docs/reading.md`](docs/reading.md) — short stories and poems for the Kindle: sources, copyright, ratings, blurbs, notes, our translations.
- [`docs/classic-puzzles.md`](docs/classic-puzzles.md) — old puzzle books with pictures: page scans, choosing, checking answers.
- [`docs/survival.md`](docs/survival.md) — old survival advice beside ours: order, official sources, drawings.
- [`sources/README.md`](sources/README.md) — what's in `sources/` and where each snapshot comes from.
