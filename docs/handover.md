# handover

Short-term note for the next session: what matters now and why. `AGENTS.md` has the layout, schemas and build commands. Rewrite this file when the job changes; it's not a log.

## who reads this data

The main consumer is chota, a family home assistant (sibling repo `../chota-bot`). It reads `dist/*.json` from disk, and every chota deploy runs `git pull` here, so what lands on `main` reaches the family the same day. Most of it ends up on paper: an 80 mm thermal receipt printed each weekday morning per kid, plus a Friday family sheet.

| File | Where it shows | Notes |
| --- | --- | --- |
| `puzzles.json` | PUZZLE box on every sheet, one a day | 164 entries (incl. 25 Fermi estimations tagged `"fermi"`), all with Socratic `hint` + `answer`. The box fits about 45 characters a line. |
| `on-this-day.json` | ready for chota | 732 curated milestones across all 366 days (`MM-DD → [entries]`, 2/day, all ≤140 chars). |
| `tv-quotes.json`, `comic-quotes.json` | QUOTE line on the sheets | Bluey works well. Leave these alone. |
| `book-quotes.json` | ready for chota / rd | 101 verbatim public-domain quotes (49 pre-1928 Wodehouse + 52 classics), tagged with `difficulty` for "guess the book". |
| `clock-quotes.json` | the clock page and TV board | All 4,685 entries now rated (`family: 3,685`, `kids: 991`, `mature: 9`, 0 `unrated`). |
| `facts.json` | ready for chota | 152 verified one-sentence facts (all ≤140 chars) across all 10 topics (including `ai`). Ready to replace bootprint.space. |
| `ideas.json` | ready for chota / rd | 90 foundational polymath ideas (`math` 32, `computing` 14, `systems` 14, `physics` 10, `biology` 10, `economics` 10), each with `summary` (≤140 chars), 3 cross-domain `shows_up_in` bridges, `socratic_prompt`, `try_it`, and verified explainer `source_url`. |

The readers are school-age kids and two parents. Short, true, fun.

## where things stand (3 Jan 2027)

- `web/index.html` + GitHub Pages (`.github/workflows/pages.yml`): zero-build static viewer over every dataset + `books.json`/`authors.json` popovers, live at https://khalido.github.io/curios/ and republished on every push to `main`. Stories, poems and old puzzles are under **Read**, and each has its own link (`#story/<slug>`). `.github/workflows/verify.yml` runs build verify + determinism on push/PR and `check_urls.py` monthly (ruff stays local).
- `book-quotes.json`: **101 verbatim public-domain entries** across 13 Gutenberg books (49 pre-1928 P.G. Wodehouse Jeeves/Psmith/Blandings + 52 classics), verified verbatim against Gutenberg plain text and Jev-vetted (`decisions/book.json`).
- `ideas.json`: **90 entries** across `math` (32), `computing` (14), `systems` (14), `physics` (10), `biology` (10), and `economics` (10). Every entry carries `summary` (≤140 chars), 3 concrete cross-domain `shows_up_in` bridges, an open-ended `socratic_prompt`, a 2-minute `try_it` experiment, and a **100% HTTP-200 verified** human-made explainer (`ciechanow.ski`, `ncase.me`, `3blue1brown.com`, `mathigon.org`, `betterexplained.com`, `samwho.dev`, `encore.dev`, `redblobgames.com`, `seeing-theory.brown.edu`, `wikipedia.org`). Prompt: `prompts/idea.md`; Jev rubric: `decisions/idea.json` (`keep=86, review=4, drop=0`).
- `on-this-day.json`: **732 entries across 366/366 calendar days (100.0% coverage, including `02-29`)** — 2 per day from Wikipedia's `feed/onthisday` API (`src/fetch_on_this_day.py`), grim-filtered + Jev-selected (`decisions/on-this-day.json`, rebalanced so almost every day pairs two distinct categories), distilled in `ko-voice` (`prompts/on-this-day.md`), and Jev-grounded (`0.98` median). Every entry is ≤134 chars (`receipt_limit: 140`) with a canonical Wikipedia `source_url`. Built deterministically by stdlib-only `src/on_this_day.py`.
- `puzzles.json`: **164 entries** (51 Gutenberg + 88 classics + 25 Fermi estimation questions in `sources/puzzle/fermi.jsonl`), all with a non-spoiler Socratic `hint`, `ko-voice` `answer`, and HTTP-200 verified `source_url` links. 162 of 164 are ≤320 chars.
- `facts.json`: **152 entries** across all 10 topics (`space`, `animals`, `ocean`, `body`, `science`, `inventions`, `history`, `words`, `australia`, `ai`), all ≤140 chars (max 138), all with HTTP-200 primary/encyclopedic `source_url` links.
- `clock-quotes.json`: **4,685 entries across 1,440/1,440 minutes (100.0% coverage)** — high-bar Jev audience rating pass stored in `sources/clock/ratings.json` (`mature >= 0.85` → only 9 entries, `kids >= 0.85` → 991, `family` → 3,685, `unrated` → 0).
- `books.json` & `authors.json` (quote-clock popover companions; prompts in `prompts/{book,author}-popover.md`, Jev rubric in `decisions/popover.json`):
  - `dist/authors.json`: **all 1,192 clock authors** (100% of quotes have an author card; 731 KB), `938` Wikipedia URLs, `1,138` Open Library records, **734 `ko-voice` blurbs** (77.6% of quotes), **399 Jev-vetted tidbits** (0 ungrounded).
  - `dist/books.json`: **1,496 entries** (89.6% of quotes; `books_overrides.json` + batched Wikipedia), `218` `ko-voice` blurbs, **56 Jev-vetted tidbits**. Combined: **81.9% of all clock quotes** have a `ko-voice` blurb and **100%** have a book or author card. Registered under `companions` in `dist/index.json`.
- Link verification (`src/check_urls.py`): checks all `source_url`s in `dist/*.json` out of band (and monthly via `.github/workflows/verify.yml`). Wikipedia pages are looked up 50 at a time through its API, because it turns away hundreds of separate requests.
- **The clock's sci-fi source has changed upstream** (about 11 lines added, 7 removed). Our snapshot is unchanged. Build with `--no-fetch` until someone has read the new quotes, because a plain `build.py` pulls them in unrated.
- `docs/book-quotes.md`: v1 shipped (`dist/book-quotes.json`, 101 quotes).

- **Stories and poems for the Kindle (2 Jan 2027):** `stories.json` has **169 stories**, each with a blurb, and `poems.json` has **139 poems**, each with a note. One XHTML file per piece. Five stories are in our own translation: three by Manto and one by Chughtai from Urdu, one by Miyazawa from Japanese. Design, sources and how to add more: [`docs/reading.md`](reading.md).
- **Classic puzzles (2 Jan 2027):** 30 from Dudeney's two books, with pictures, for a puzzle a week in chota's Kindle edition. KO has seen the first 10 and likes them, old-timey manners included; the next 20 are new. More come in batches, and we publish only what we pick: [`docs/classic-puzzles.md`](classic-puzzles.md).
- **How we choose things** is now written down: look at about ten old sources, pick one, add a blurb or our own modern version: [`docs/curating.md`](curating.md). The newest to use it is survival.
- **Survival (3 Jan 2027):** ten old skills beside what we'd do now, with six drawings of our own. KO has seen them all. More when KO wants them: [`docs/survival.md`](survival.md).

## what to do next

0. **Stories and poems:** try chota's book on a real Kindle (footnotes, italics, verse line breaks). KO hasn't read the five translations yet; doubtful lines are in each file's `translator_notes`. KO's rules: never change an author's words, and keep the charm and humour of the Urdu.

1. **Wire into `chota-bot` / `rd`:** swap `tools/bootprint.ts` for `dist/facts.json`, add a daily `dist/on-this-day.json` lookup (`onThisDay[mmdd]`), use `dist/ideas.json` for an *Idea of the Day* box + Socratic tutor chat opener, use `dist/book-quotes.json` for Friday "guess the book", use `puzzles.json`'s `hint` + `fermi` tag (plus `question.length <= 320` on receipts), and load `dist/books.json` + `dist/authors.json` for quote-clock popovers.
2. **Grow `facts.json` or `book-quotes.json` only when rotation feels thin** after real family use.

## rules

- Don't edit `../chota-bot`. If chota needs a change, add it under "for chota" below.
- No real family names; this repo is public.
- Build core stays stdlib-only. Scrapers and the judging script may use deps (`scrape` group, or a separate script).
- Commit only when KO asks.

## for chota

- **Stories and poems are in `dist/`.** `stories.json` and `poems.json` are the indexes, and `path` points at a clean XHTML fragment that drops into an EPUB chapter. Print `blurb` before a story and `note` after a poem. Use `hook` on a contents page. Filter on `rating`, `age_from` and `content_notes`: four stories and two poems are `mature`, so they vanish if you drop that tier. Styles are in `dist/reading.css`. What you can rely on is in [`docs/reading.md`](reading.md).

- **Classic puzzles:** `classic-puzzles.json` is the index. Each has a question at `path`, an answer at `answer_path` and its pictures in `images`, all under `dist/classic-puzzle/`. Link to `hint`, and print `answer_note` after the answer where there is one. Keep puzzles in a `series` in order of `number`. Fields: [`dist/README.md`](../dist/README.md).

- **Survival:** `survival.json` is the index, and `path` is one finished card with its pictures beside it in `dist/survival/images/`. Always print a card whole: some of the old advice is dangerous, and ours comes first. Print the names and dates in `sources` at the end, in small type.

- When `dist/facts.json` exists, chota swaps `tools/bootprint.ts` for a daily pick from it.
- `dist/on-this-day.json` is keyed `"MM-DD"` (all 366 days, 2 entries/day, all ≤134 chars). `year` is a signed integer (negative = BCE, e.g. `06-15` has `-763` → format `year < 0` as `${Math.abs(year)} BCE`, otherwise `${year}`), then `${yearLabel} — ${entry.event}`. Rotate or pick the first `kids`-rated item on kid receipts and show both on the Friday family sheet or kiosk.
- Filter `puzzles.json` by `question.length <= 320` when printing the 80 mm receipt box (longer puzzles stay in the dataset for screen/Friday-sheet use).
- Every puzzle now carries a 1-sentence Socratic `hint` right beside `answer`: print `hint` as a small nudge (or offer it on demand in chat) before revealing yesterday's `answer`.
- `dist/ideas.json` is a flat array of 90 polymath idea cards (`math`, `physics`, `computing`, `systems`, `biology`, `economics`). On receipts, print `name`, `summary` (all ≤134 chars), and `socratic_prompt` (optional `try_it` on the Friday family sheet). In Telegram/WhatsApp or `rd`, use `socratic_prompt` to kick off a Socratic back-and-forth and share `source_url` (`explainer_title`, `explainer_type`) when they want to explore further.
- Quote clock page can load `dist/books.json` + `dist/authors.json` for click/hover popovers (`blurb`, `tidbit`, `wikipedia_url`, `cover_url` / `photo_url`, `years`).
