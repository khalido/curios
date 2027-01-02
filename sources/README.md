# sources/

Raw upstream data, committed as snapshots — one folder per dataset. The build
reads only these snapshots, so it's reproducible offline and survives an
upstream disappearing.

`sources/` holds data only — `*.csv` and `*.jsonl` snapshots. The scrapers
that produced them live in `src/fetch_*.py`; a scraper and its snapshot are a
pair, the scraper kept so the scrape is reproducible.

## clock/

| File | Rows | Used by build? | Description |
| --- | ---: | --- | --- |
| [`johannesne.csv`](clock/johannesne.csv) | ~3,600 | ✅ | Pipe-separated CSV: `time \| time_phrase \| quote \| title \| author \| nsfw`. From [JohannesNE/literature-clock](https://github.com/JohsEnevoldsen/literature-clock) — the canonical, actively-maintained literary-clock dataset. |
| [`scifi-fantasy.csv`](clock/scifi-fantasy.csv) | ~1,400 | ✅ | Same shape as JohannesNE, RFC 4180 quoted. From [brianpipa/literaryclock-scifi-fantasy](https://github.com/brianpipa/literaryclock-scifi-fantasy) — a focused sci-fi/fantasy curation. ~87% not in JohannesNE. |
| [`curios-gaps.jsonl`](clock/curios-gaps.jsonl) | 9 | ✅ | Verified literary, poetry, memoir, and diary quotes filling the final 9 empty minutes to bring clock coverage to 1,440/1,440 (100%). |
| [`ratings.json`](clock/ratings.json) | 3,352 | ✅ | High-bar Jev audience ratings (`kids: 990`, `family: 2,353`, `mature: 9`) applied by `src/clock.py` to upstream `unrated` CSV rows without modifying the upstream CSVs. |
| [`books_overrides.json`](clock/books_overrides.json) | 6 | ✅ (enrich) | Manual `title → Open Library work ID` overrides for top unmatched books (Murakami, Archer, P.D. James, etc.) read by `src/enrich_books.py`. |
| [`urdu.jsonl`](clock/urdu.jsonl) | 34 | ❌ parked | Hand-curated Urdu shers, verified against [Rekhta.org](https://www.rekhta.org/). Bucketed by time-of-day. Not yet wired into the build — see the mapping below. |
| [`guardian-2011.csv`](clock/guardian-2011.csv) | 935 | ❌ historical | The original Guardian 2011 crowd-sourced list. Long since absorbed by JohannesNE; preserved in case the Guardian takes the [page](https://www.theguardian.com/books/table/2011/apr/21/literary-clock) down. Produced by `src/fetch_guardian.py`. |

`johannesne.csv` and `scifi-fantasy.csv` are re-fetched on every `uv run python src/build.py` (by `clock.py` itself, not a scraper). Pass `--no-fetch` to use the committed snapshots.

## on-this-day/

| File | Rows | Used by build? | Description |
| --- | ---: | --- | --- |
| [`wikipedia.jsonl`](on-this-day/wikipedia.jsonl) | 732 | ✅ | 2 curated milestones per calendar day across all 366 days (including `02-29`), fetched via `src/fetch_on_this_day.py` from Wikipedia's `feed/onthisday/events/{MM}/{DD}` API, grim-filtered + Jev-selected (`decisions/on-this-day.json`), distilled to ≤140 chars (`prompts/on-this-day.md`), and Jev-grounded against the Wikipedia source text. |

## tv/

| File | Rows | Used by build? | Description |
| --- | ---: | --- | --- |
| [`bluey.jsonl`](tv/bluey.jsonl) | 89 | ✅ | Bluey quotes scraped from [cubbyathome.com](https://www.cubbyathome.com/bluey-quotes-80049565). All `rating: "kids"`. Produced by `src/fetch_bluey.py`. |

The build picks up every `*.jsonl` in `tv/` automatically. A `movie/` and `book/` folder follow the same pattern — create them when you add the first source for those datasets.

## comic/

| File | Rows | Used by build? | Description |
| --- | ---: | --- | --- |
| [`calvin-hobbes.jsonl`](comic/calvin-hobbes.jsonl) | 122 | ✅ | Calvin and Hobbes quotes scraped from [TVTropes](https://tvtropes.org/pmwiki/pmwiki.php/Quotes/CalvinAndHobbes). All `rating: "family"`. Produced by `src/fetch_calvin_hobbes.py` (TVTropes is bot-blocked, so it fetches via the Wayback Machine). |

## book/

| File | Rows | Used by build? | Description |
| --- | ---: | --- | --- |
| [`sources.json`](book/sources.json) | 13 books | ✅ (fetch) | Registry of public-domain Project Gutenberg books fetched by `src/fetch_gutenberg.py`. |
| [`wodehouse.jsonl`](book/wodehouse.jsonl) | 49 | ✅ | Verbatim quotes from 6 pre-1928 P.G. Wodehouse Jeeves, Psmith, and Blandings books, verified against Gutenberg plain text and vetted by Jev (`decisions/book.json`). |
| [`classics.jsonl`](book/classics.jsonl) | 52 | ✅ | Verbatim quotes from 7 public-domain classics (*Alice*, *Wind in the Willows*, *Treasure Island*, *Sherlock Holmes*, *Pride and Prejudice*, *Importance of Being Earnest*, *Around the World in Eighty Days*). |

## story/ and poem/

| File | Rows | Used by build? | Description |
| --- | ---: | --- | --- |
| [`story/picks.json`](story/picks.json), [`poem/picks.json`](poem/picks.json) | 169, 139 | ✅ | Where each piece's text lives: [Standard Ebooks](https://standardebooks.org/)' git repos at a pinned commit, Project Gutenberg, Wikisource at a pinned revision, or our own translation. Kept by hand. |
| `*/text/*.xhtml`, `*/texts.json` | one per pick | ✅ | The texts themselves, from `src/fetch_texts.py`. |
| `*/ratings.json` | one per pick | ✅ | Age, content notes and a one-line hook, from `src/rate_texts.py`. |
| `*/tags.json` | one per pick | ✅ | Jev's probability for every category and tag, from `src/tag_texts.py`. |
| `story/blurbs.json` | one per story | ✅ | The blurb printed before a story, from `src/blurb_stories.py`. |
| `poem/notes.json` | one per poem | ✅ | The note printed after a poem, with the quote behind each fact, from `src/note_poems.py`. |
| [`story/manto/`](story/manto/), [`story/chughtai/`](story/chughtai/), [`story/miyazawa/`](story/miyazawa/) | 5 stories | via `text/` | Originals (`.ur.md`, `.ja.md`) from Urdu Wikisource and Aozora Bunko, our English (`.en.md`) and another model's check of it (`.check.md`). Listed by `src/translations.py`. |

Design and copyright notes: [`docs/reading.md`](../docs/reading.md).

## classic-puzzle/

| File | Entries | Used | What it is |
| --- | --- | --- | --- |
| [`classic-puzzle/picks.json`](classic-puzzle/picks.json) | 30 | ✅ | Puzzles from Dudeney's *Amusements in Mathematics* (1917) and *The Canterbury Puzzles* (1919): hint, picture positions, how the answer was checked. Kept by hand. |
| `classic-puzzle/texts.json`, `text/` | 30 | ✅ | Words from Project Gutenberg and pictures from Internet Archive scans, by `src/fetch_classic_puzzles.py`. |

## survival/

Old survival advice beside ours. Design: [`docs/survival.md`](../docs/survival.md).

| File | Entries | Status | Notes |
| --- | --- | --- | --- |
| [`survival/picks.json`](survival/picks.json), `cards/`, `drawings/` | 10 | ✅ | Which passage, our words round it, our drawings, and the official pages behind them. Kept by hand. |
| `survival/texts.json`, `old/`, `images/` | 10 | ✅ | The old words and pictures, from five Project Gutenberg books, by `src/fetch_survival.py`. |

## puzzle/

One file per canonical `category`. The build globs every `*.jsonl` here regardless of filename, validates `category` against `PUZZLE_CATEGORIES`, enforces `source_url` and `max_length: 600`, and records receipt-fit counts (≤320 chars) in `dist/stats.json`.

Sources: **51 public-domain Project Gutenberg puzzles** — Henry Dudeney (*Amusements in Mathematics* `#16713`, *The Canterbury Puzzles* `#27635`), Lewis Carroll (*A Tangled Tale* `#29042`), and *The Book of Riddles* (`#36571`) — plus **88 tightened classics** (`curios-opus-4.7` / `curios-opus-4.8`) backfilled with verified reference `source_url`s. Every entry carries `difficulty` (`easy`/`medium`/`hard`), a Socratic `hint` (`prompts/puzzle-hint.md`), `answer`, and `source_url`.

| File (category) | Rows | Description |
| --- | ---: | --- |
| [`logic.jsonl`](puzzle/logic.jsonl) | 28 | Logic, kinship, river/pulley crossings, knights/knaves, hats, and detective deductions (Dudeney, Carroll, Smullyan, Conan Doyle, classics). |
| [`math.jsonl`](puzzle/math.jsonl) | 43 | Counter-intuitive math, rates, clocks, counting, probability, and classic Dudeney/Carroll arithmetic problems. |
| [`science.jsonl`](puzzle/science.jsonl) | 14 | "Why does X happen" physics, astronomy, and everyday science puzzles (plus Dudeney's *Carpenter's Puzzle*). |
| [`spatial.jsonl`](puzzle/spatial.jsonl) | 19 | Visualisation, geometry, packing, and unfolding (*The Spider and the Fly*, painted cubes, Möbius strip, nine dots, bookworm). |
| [`riddle.jsonl`](puzzle/riddle.jsonl) | 22 | 10 verbatim 19th-century verse riddles from Gutenberg's *The Book of Riddles* plus 12 classic folk riddles. |
| [`wordplay.jsonl`](puzzle/wordplay.jsonl) | 13 | Anagrams, keyboard/letter tricks, Dudeney's *Paradox Party* wordplay, and Carroll's *The Pigs*. |
| [`fermi.jsonl`](puzzle/fermi.jsonl) | 25 | Order-of-magnitude Fermi estimation questions (`category: math/science`, tagged `"fermi"`), each with a Socratic decomposition `hint` and chain-of-numbers `answer`. |

## fact/

One file per canonical topic (`FACT_CATEGORIES` in `src/flat.py`). Every entry is one concrete sentence under 140 characters (fits two lines on an 80 mm thermal receipt) with an HTTP-verified `source_url` to a primary or encyclopedic source (NASA, NOAA, Britannica, Smithsonian, Australian Museum, CSIRO, NIH, Merriam-Webster, Nobel Prize, DeepMind, arXiv, etc.) and vetted by Jev via `src/judge.py`.

| File (category) | Description |
| --- | --- |
| `space.jsonl` | Planetary extremes, moons, spacecraft, and orbital physics (NASA, ESA, Britannica). |
| `animals.jsonl` | Surprising animal biology, senses, and behaviour (Australian Museum, Smithsonian, Britannica). |
| `ocean.jsonl` | Deep sea, currents, reefs, and marine life (NOAA, Smithsonian, CSIRO, Britannica). |
| `body.jsonl` | Human anatomy, senses, and biology (NIH, MedlinePlus, Cleveland Clinic, Britannica). |
| `science.jsonl` | Physics, chemistry, materials, and measurement (CERN, NIST, CSIRO, USGS, Britannica). |
| `inventions.jsonl` | Real origins of everyday inventions (Smithsonian, Lemelson-MIT, Britannica). |
| `history.jsonl` | Vivid, verified historical milestones (Britannica, British Museum, UNESCO). |
| `words.jsonl` | Word origins, writing systems, and language facts (Merriam-Webster, Britannica). |
| `australia.jsonl` | Australian wildlife, geology, and science (Australian Museum, CSIRO, Geoscience Australia, Parks Australia, BOM). |
| `ai.jsonl` | Real things AI has done — verified proofs, lab discoveries, robotics, and science milestones. |

## idea/

One file per canonical domain (`IDEA_CATEGORIES` in `src/flat.py`). Every entry pairs a short `summary` (≤140 chars), three cross-domain `shows_up_in` bridges, a `socratic_prompt`, a 2-minute `try_it` experiment, and an HTTP-verified `source_url` to a curated human-made explainer (`ciechanow.ski`, `ncase.me`, `3blue1brown.com`, `mathigon.org`, `betterexplained.com`, `samwho.dev`, `encore.dev`, `redblobgames.com`, `seeing-theory.brown.edu`, `wikipedia.org`), vetted by Jev (`decisions/idea.json`).

| File (category) | Rows | Description |
| --- | ---: | --- |
| [`math.jsonl`](idea/math.jsonl) | 32 | Core mathematical lenses — Pigeonhole, Bayes, Graph Theory, Logarithms, Fourier, Fractals, Game Theory, Primes, Topology, Chaos, Voronoi, Pascal's Triangle, Power Laws, Base Rates, etc. |
| [`physics.jsonl`](idea/physics.jsonl) | 10 | Waves, GPS/relativity, gear ratios, lift, optics, square-cube law, Fermi estimation, seasons, inverse-square, bicycle steering. |
| [`computing.jsonl`](idea/computing.jsonl) | 14 | Big-O, entropy, hashing, Bloom filters, A*, error-correcting codes, floating point, Turing machines, neural nets, reservoir sampling, public-key crypto, evals & hill-climbing, compression, Game of Life. |
| [`systems.jsonl`](idea/systems.jsonl) | 14 | Feedback loops, emergence, synchronization, queueing, load balancing, contagion, voting systems, survivorship bias, Goodhart's law, commons, comparative advantage, correlation vs causation, map vs territory, Occam's razor. |
| [`biology.jsonl`](idea/biology.jsonl) | 10 | Natural selection, DNA as digital code, homeostasis, symbiosis, keystone species, convergent evolution, photosynthesis, neuroplasticity, circadian rhythms, epidemic thresholds (R0). |
| [`economics.jsonl`](idea/economics.jsonl) | 10 | Opportunity cost, compounding & Rule of 72, supply & demand, sunk cost fallacy, marginal thinking, network effects, externalities, information asymmetry, perverse incentives, division of labor. |

## urdu bucket → HH:MM mapping

The Urdu source uses time-of-day buckets, not minute precision — classical
Urdu poetry references times-of-day ("subah", "sham", "raat"), not clock
numbers. When wired into the build, each bucket maps to a canonical minute:

| Bucket | Time | Notes |
| --- | --- | --- |
| `sahar` | 05:15 | pre-dawn |
| `subah` | 06:30 | morning |
| `dopahar` | 12:00 | midday |
| `sham` | 18:00 | evening |
| `raat` | 21:00 | night |

Each entry carries both the mapped `time` and the original `bucket` so the
mapping stays re-tunable without re-editing entries.

## adding a new source

See [`docs/build-notes.md`](../docs/build-notes.md#adding-a-new-source) and the
"adding a source" section of [`AGENTS.md`](../AGENTS.md).
