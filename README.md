# curios

A curated library of content datasets for dashboards, kiosks, and daily briefs. Quote datasets (literary clock, books, TV, comics), an on-this-day calendar, a puzzle + Fermi pool with Socratic hints, short verified facts, polymath idea cards, and full short stories, poems, old picture puzzles and old survival skills — plain JSON files, no accounts, no API. Grab a file from [`dist/`](dist/) and wire it in, or browse everything in the static viewer (`web/index.html`, published via GitHub Pages).

Fetch a dataset directly without cloning:

```
https://raw.githubusercontent.com/khalido/curios/refs/heads/main/dist/clock-quotes.json
```

Swap the filename for any built file in the table below.

## the datasets

| Dataset | File | Shape | What it is |
| --- | --- | --- | --- |
| clock | [`dist/clock-quotes.json`](dist/clock-quotes.json) | `{ "HH:MM": [entry, ...] }` | Literary quotes that mention a time of day — for [literary clocks](https://www.instructables.com/Literary-Clock-Made-From-E-reader/). At 17:30 the screen shows a passage that says "half past five". |
| on-this-day | [`dist/on-this-day.json`](dist/on-this-day.json) | `{ "MM-DD": [entry, ...] }` | 732 curated science, space, invention, exploration, and history milestones across all 366 calendar days (including `02-29`). |
| tv | [`dist/tv-quotes.json`](dist/tv-quotes.json) | `[entry, ...]` | Quotes from TV shows, tagged with show, speaker, episode. |
| comic | [`dist/comic-quotes.json`](dist/comic-quotes.json) | `[entry, ...]` | Quotes from comic strips, with speaker and strip date. |
| movie | — | `[entry, ...]` | Movie quotes. Planned, no entries yet. |
| book | [`dist/book-quotes.json`](dist/book-quotes.json) | `[entry, ...]` | 101 verbatim public-domain book quotes (49 pre-1928 P.G. Wodehouse + 52 classics), tagged with `difficulty` for "guess the book". |
| puzzle | [`dist/puzzles.json`](dist/puzzles.json) | `[entry, ...]` | 164 puzzles, riddles, and 25 Fermi estimations across six categories, each with a `difficulty`, non-spoiler `hint`, `answer`, and `source_url`. |
| fact | [`dist/facts.json`](dist/facts.json) | `[entry, ...]` | 152 short verified facts across ten topics, each under 140 characters with a primary `source_url`. |
| idea | [`dist/ideas.json`](dist/ideas.json) | `[entry, ...]` | 90 foundational math and cross-domain polymath ideas (`math`, `physics`, `computing`, `systems`, `biology`, `economics`), each with cross-domain bridges, a Socratic prompt, a mini experiment, and a curated explainer URL. |
| story | [`dist/stories.json`](dist/stories.json) | `[entry, ...]` | 169 short stories in full, each with a blurb, an age, content notes and tags. The text is in `dist/story/<slug>.xhtml`, ready to drop into an EPUB. Five are in our own translation from Urdu and Japanese. |
| poem | [`dist/poems.json`](dist/poems.json) | `[entry, ...]` | 139 poems in full, each with a short note to read after it. |
| classic-puzzle | [`dist/classic-puzzles.json`](dist/classic-puzzles.json) | `[entry, ...]` | 30 puzzles from Henry Dudeney's books with their original pictures, a hint and the answer. Question and answer are in `dist/classic-puzzle/`, ready to drop into an EPUB. |
| survival | [`dist/survival.json`](dist/survival.json) | `[entry, ...]` | 10 old survival skills, such as the bowline and what to do if you're lost: the old book's page beside what we'd do now. Cards are in `dist/survival/`, ready to drop into an EPUB. |

Discover everything programmatically from [`dist/index.json`](dist/index.json) — a machine-readable catalog of the built datasets (filename, fetch URL, shape, fields, counts, `schema_version`). Per-dataset build metrics (coverage, per-source breakdowns) live in [`dist/stats.json`](dist/stats.json); the full per-file schema with examples is in [`dist/README.md`](dist/README.md).

## clock

**4,685 quotes across all 1,440 of 1,440 minutes — 100% coverage.**

```json
{
  "quote": "It was half-past five before Holmes returned…",
  "before": "It was ",
  "time_phrase": "half-past five",
  "after": " before Holmes returned…",
  "title": "The Sign of Four",
  "author": "Sir Arthur Conan Doyle",
  "rating": "family",
  "lang": "en",
  "source": "johannesne"
}
```

`dist/clock-quotes.json` is keyed `"HH:MM" → [entries]`. Look up the current minute, pick an entry.

- `before` / `time_phrase` / `after` — the quote split around the time mention, in reading order; `before + time_phrase + after` reconstructs `quote`. Wrap `time_phrase` in `<mark>` for highlighted rendering. Both `before` and `after` are `null` when the phrase couldn't be located in the quote (rare) — null-check before concatenating.
- The `quote` field can contain real `\n` newlines (from `<br>` upstream).

## on-this-day

**732 entries across all 366 of 366 calendar days (including `02-29`) — 2 curated milestones per day.**

```json
{
  "year": 1969,
  "event": "Apollo 11 landed on the Moon's Sea of Tranquility before Neil Armstrong and Buzz Aldrin walked on the surface.",
  "category": "space",
  "rating": "kids",
  "lang": "en",
  "source": "wikipedia-onthisday",
  "source_url": "https://en.wikipedia.org/wiki/Apollo_program"
}
```

`dist/on-this-day.json` is the calendar twin to `clock-quotes.json`, keyed `"MM-DD" → [entries]` sorted chronologically by `year` (signed integer; negative values are BCE, e.g. `-763` = `763 BCE`). Every entry comes from Wikipedia's `feed/onthisday` API, filtered away from grim war/crime events and rewritten to one concrete sentence under 140 characters (fits two lines on an 80 mm thermal receipt alongside `year`), with a canonical Wikipedia `source_url`. Eight categories: `space`, `science`, `inventions`, `exploration`, `nature`, `culture`, `history`, `australia`.

## tv

```json
{
  "quote": "Remember, I'll always be here for you, even if you can't see me, because I love you.",
  "speaker": "Chilli",
  "show": "Bluey",
  "season": 2,
  "episode_title": "Sleepytime",
  "tags": ["family"],
  "rating": "kids",
  "lang": "en",
  "source": "bluey-cubbyathome",
  "source_url": "https://www.cubbyathome.com/bluey-quotes-80049565"
}
```

`dist/tv-quotes.json` is a flat array. `season` and `episode_title` are `null` when the source doesn't pin the quote to an episode.

## comic

```json
{
  "quote": "Hobbes: Whatcha doin'?\nCalvin: I'm writing my autobiography.\nHobbes: But you're just six years old.\nCalvin: I've only got one sheet of paper.",
  "speaker": null,
  "comic": "Calvin and Hobbes",
  "date": "1987-01-05",
  "tags": ["art"],
  "rating": "family",
  "lang": "en",
  "source": "calvin-hobbes-tvtropes",
  "source_url": "https://tvtropes.org/pmwiki/pmwiki.php/Quotes/CalvinAndHobbes"
}
```

`dist/comic-quotes.json` is a flat array. Most entries are multi-speaker exchanges — the speaker labels sit inline in `quote` (newline-separated) and `speaker` is `null`; single-speaker quotes set `speaker`. `date` is the strip's publication date, `null` when unknown.

## book

```json
{
  "quote": "Psmith rarely jumped. He entered the cab with something of the stateliness of an old Roman Emperor boarding his chariot.",
  "author": "P.G. Wodehouse",
  "title": "Psmith in the City",
  "year": 1910,
  "difficulty": "easy",
  "tags": ["wodehouse", "psmith", "humor"],
  "rating": "kids",
  "source": "gutenberg",
  "source_url": "https://www.gutenberg.org/ebooks/6753",
  "lang": "en"
}
```

`dist/book-quotes.json` is a flat array of **101 verbatim public-domain quotes** (49 from six pre-1928 P.G. Wodehouse Jeeves, Psmith, and Blandings books + 52 from seven classics: *Alice's Adventures in Wonderland*, *The Wind in the Willows*, *Treasure Island*, *The Adventures of Sherlock Holmes*, *Pride and Prejudice*, *The Importance of Being Earnest*, and *Around the World in Eighty Days*). Works straight as a daily quote line or as a "guess the book" game using `difficulty` (`easy`/`medium`/`hard`).

## puzzle

```json
{
  "question": "You drive to your grandma's at 30 mph, then return along the same road at 60 mph.\nWhat is your average speed for the round trip?",
  "hint": "Try 60 miles each way—what is the total distance divided by the total time?",
  "answer": "40 mph, not 45. At 60 miles each way, going takes 2 hours and returning takes 1. That is 120 miles in 3 hours, or 40 mph. Averaging speeds works only for equal times, not equal distances.",
  "category": "math",
  "difficulty": "medium",
  "tags": ["trap", "rates"],
  "rating": "family",
  "lang": "en",
  "source": "curios-opus-4.7",
  "source_url": "https://en.wikipedia.org/wiki/Harmonic_mean",
  "attribution": "classic"
}
```

`dist/puzzles.json` is a flat array of **164 sourced puzzles** (51 public-domain Project Gutenberg puzzles by Henry Dudeney, Lewis Carroll, and *The Book of Riddles*, 88 classic math/logic/science puzzles, and **25 Fermi estimation questions** tagged `"fermi"`). Two fields to filter on, and they're independent:

- `category` — one of six canonical buckets: `logic`, `math`, `science`, `spatial`, `riddle`, `wordplay`. The finer label (`trap`, `mystery`, `knights-knaves`, `anagram`, …) is in the optional `tags` array.
- `difficulty` — `easy` < `medium` < `hard`, separate from `rating`. A `kids` puzzle can be `hard`; a `family` one `easy`. So a kids' kiosk can show easy kids puzzles, a pub screen hard ones.

Every entry ships both a one-sentence Socratic `hint` (a nudge without giving the answer away) and an `answer` with a short *why* — so a consumer can print `question` + `hint` on the morning sheet and reveal `answer` later, or offer a progressive hint in chat. Both are optional in the schema. Every entry also carries a verified `source_url` (Project Gutenberg page or primary reference). `attribution` credits a known originator or `classic` for folk puzzles. Longer puzzles use real `\n` newlines to split the scene from the question; render them as line breaks. Consumers with tight layouts (like an 80 mm thermal receipt) can filter by `question.length <= 320` (137 of 139 fit). Per-category, per-difficulty, and length stats are in [`dist/index.json`](dist/index.json) and [`dist/stats.json`](dist/stats.json).

## fact

```json
{
  "fact": "A platypus shuts its eyes, ears, and nostrils underwater, tracking prey through 40,000 electric sensors in its bill.",
  "category": "animals",
  "rating": "kids",
  "lang": "en",
  "source": "australian-museum",
  "source_url": "https://australian.museum/learn/animals/mammals/platypus/"
}
```

`dist/facts.json` is a flat array of **152 verified one-sentence facts** across ten topics (`space`, `animals`, `ocean`, `body`, `science`, `inventions`, `history`, `words`, `australia`, `ai`). Every entry fits within 140 characters (two receipt lines) and links to a primary or encyclopedic `source_url` (NASA, NOAA, Britannica, Smithsonian, Australian Museum, CSIRO, NIH, Nobel Prize, DeepMind, Merriam-Webster).

## idea

```json
{
  "name": "Graph Theory",
  "summary": "Strip a messy map down to dots and lines to solve routing, network, and scheduling problems.",
  "shows_up_in": [
    "Subway maps dropping real distances to show only stops and links",
    "Social networks counting handshakes between two strangers",
    "Internet routers dodging broken undersea cables"
  ],
  "socratic_prompt": "Why can you trace some stick drawings in one stroke without lifting your pen, while others force a jump?",
  "try_it": "Draw a house with an X inside and count lines at each corner. Odd corners must be your start or finish.",
  "explainer_title": "Mathigon — The Bridges of Königsberg",
  "explainer_type": "interactive",
  "source_url": "https://mathigon.org/course/graph-theory/bridges",
  "category": "math",
  "difficulty": "easy",
  "rating": "kids",
  "source": "mathigon",
  "lang": "en"
}
```

`dist/ideas.json` is a flat array of **90 foundational polymath ideas**, anchored in `math` (32) alongside `computing` (14), `systems` (14), `physics` (10), `biology` (10), and `economics` (10). Every entry carries:

- `summary` — one concrete sentence under 140 characters (max 134; fits an 80 mm thermal receipt).
- `shows_up_in` — three cross-domain bridges showing the same pattern in different worlds.
- `socratic_prompt` — an open-ended "how / why / what-if" question for breakfast-table talk or a Socratic chat tutor.
- `try_it` — optional 2-minute physical or scrap-paper experiment.
- `source_url` + `explainer_title` + `explainer_type` (`interactive`, `video`, or `article`) — pointing to curated human-made explainers (Bartosz Ciechanowski, Nicky Case, 3Blue1Brown, Mathigon, BetterExplained, Sam Who Writes, Red Blob Games, Seeing Theory, Wikipedia), all HTTP-verified.

## shared fields

Entries are **flat** — shared fields and type-specific fields sit side by side, with no nested `{ meta, payload }` envelope. That keeps parsing trivial on constrained consumers (a Pi Pico printing a daily brief). Each `dist/` file is type-homogeneous, so the content type is the filename — entries don't repeat it.

Three fields are common to every entry of every dataset:

- `rating` — audience rating, an ordered scale `kids` < `family` < `mature`, plus `unrated`. `kids` is young children (Bluey); `family` covers general and teen content (~PG-13); `mature` is adults-only; `unrated` is not-yet-graded — kept by default, not a danger signal. The usual filter is "drop `mature`"; a kids'-only consumer keeps just `kids`.
- `lang` — language code, currently always `"en"`.
- `source` — which source the entry came from. Useful for filtering.

Quote datasets (clock, tv, comic, movie, book) additionally share a `quote` field. Type-specific fields vary — see [`dist/README.md`](dist/README.md) for each dataset's full schema.

## book & author enrichment

Two optional companion files enrich the clock dataset for book/author popovers (listed under `companions` in [`dist/index.json`](dist/index.json)):

- **[`dist/books.json`](dist/books.json)** — **1,496 books** (~89.6% of clock-quote occurrences), keyed by quote title (`books[quote.title]`). Carries Open Library covers, first publish year, descriptions, plus `wikipedia_url` and short `blurb` (218) / `tidbit` (56) hooks on the highest-frequency titles.
- **[`dist/authors.json`](dist/authors.json)** — **all 1,192 clock authors** (100% of clock-quote occurrences), keyed by author name (`authors[quote.author]`). Carries `years`, `books_in_clock`, `photo_url`, `wikipedia_url` (938), `openlibrary_url` (1,138), plus short `blurb` (734) and `tidbit` (399) hooks.

```json
// books["Slaughterhouse-Five"]
{
  "openlibrary_url": "https://openlibrary.org/works/OL98459W",
  "wikipedia_url": "https://en.wikipedia.org/wiki/Slaughterhouse-Five",
  "cover_url": "https://covers.openlibrary.org/b/id/12727001-L.jpg",
  "author": "Kurt Vonnegut",
  "first_publish_year": 1968,
  "blurb": "…",
  "tidbit": "…"
}

// authors["P.G. Wodehouse"]
{
  "name": "P.G. Wodehouse",
  "quote_count": 12,
  "books_in_clock": ["Three Men and a Maid", "Uncle Fred in the Springtime", "Jeeves and the Feudal Spirit"],
  "years": "1881–1975",
  "wikipedia_url": "https://en.wikipedia.org/wiki/P._G._Wodehouse",
  "openlibrary_url": "https://openlibrary.org/authors/OL14090681A",
  "photo_url": "https://…",
  "blurb": "Feather-light British farce where hapless aristocrats land in absurd scrapes and calm valets rescue them. Jeeves and Bertie Wooster never age.",
  "tidbit": "After leaving school he took a job at a bank, disliked the work, and turned to writing stories in his spare time."
}
```

Not every entry has every optional field (`cover_url`, `photo_url`, `blurb`, `tidbit`), so fall back gracefully. The Open Library cover URL serves the `-L` size — swap for `-S`/`-M` if you want smaller. Design notes: [`docs/enrichment.md`](docs/enrichment.md).

## rebuild

Requires [uv](https://docs.astral.sh/uv/). First-time setup: `uv sync`.

```bash
uv run python src/build.py                 # build every dataset
uv run python src/build.py --only tv       # build one
uv run python src/build.py --no-fetch      # use committed sources/, skip the network
uv run python src/build.py --verify        # check the existing outputs
```

The build is deterministic — a no-source-changed run produces a byte-identical diff.

## sources

Each dataset is built from snapshots committed under [`sources/`](sources/), so the build is reproducible offline.

- clock — [JohannesNE/literature-clock](https://github.com/JohsEnevoldsen/literature-clock) (3,459 kept), [brianpipa/literaryclock-scifi-fantasy](https://github.com/brianpipa/literaryclock-scifi-fantasy) (1,217 kept), 9 verified gap-fills in [`sources/clock/curios-gaps.jsonl`](sources/clock/curios-gaps.jsonl) (100% minute coverage), and high-bar Jev audience ratings in [`sources/clock/ratings.json`](sources/clock/ratings.json) (`family: 3,685`, `kids: 991`, `mature: 9`, 0 `unrated`).
- on-this-day — Wikipedia's [On This Day REST feed](https://en.wikipedia.org/api/rest_v1/feed/onthisday/events/07/20), filtered and curated to 2 family-friendly milestones per calendar day (732 total across 366 days).
- book — 101 verbatim quotes from 13 public-domain Project Gutenberg books (6 pre-1928 P.G. Wodehouse + 7 classics), tracked in [`sources/book/sources.json`](sources/book/sources.json).
- tv — scraped one page at a time; the Bluey set is from [cubbyathome.com](https://www.cubbyathome.com/bluey-quotes-80049565).
- comic — the Calvin and Hobbes set is from [TVTropes](https://tvtropes.org/pmwiki/pmwiki.php/Quotes/CalvinAndHobbes).
- puzzle — 51 public-domain Project Gutenberg puzzles (Dudeney, Carroll, *The Book of Riddles*) + 88 sourced classics + 25 Fermi estimation puzzles, all with verified `source_url`.
- fact — 152 one-sentence facts across 10 topics, each with a verified primary/encyclopedic `source_url`.
- idea — 90 foundational polymath ideas (`math`, `physics`, `computing`, `systems`, `biology`, `economics`) linking to verified human-made interactive, video, and article explainers.

## static preview (github pages)

[`web/index.html`](web/index.html) is a zero-build static browser for every dataset in `dist/` (live literary clock with book/author popovers, On This Day, Puzzles with progressive hints, Ideas, Guess the Book, stories, poems and survival cards to read, Facts, and Catalog). Preview locally with `uv run python -m http.server` and open `http://localhost:8000/web/`. `.github/workflows/pages.yml` deploys `web/` + `dist/` automatically to GitHub Pages on push to `main`.

Full provenance and how to add a source: [`sources/README.md`](sources/README.md), [`docs/sources.md`](docs/sources.md), [`docs/build-notes.md`](docs/build-notes.md).

## license

Code is MIT. Stories and poems are full texts that are in the US public domain (`free_in: "US"`), or free in Pakistan with an unclear US status (`"PK"`, four stories): check your own country's rules. Quote excerpts are short fragments of copyrighted works used as dataset annotations — see each upstream source for its own sourcing context.
