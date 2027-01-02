# dist/

Generated datasets — the deliverables. **Don't hand-edit the `.json` files**;
they're rebuilt by `uv run python src/build.py`. Grab one and wire it into a
dashboard, kiosk, or daily brief.

Fetch any built file directly without cloning the repo:

```
https://raw.githubusercontent.com/khalido/curios/refs/heads/main/dist/<filename>
```

## index.json — start here

A machine-readable catalog of the built datasets — fetch this one file to
discover what's available without scraping a README. Each entry gives the
filename, a direct fetch `url`, the `shape` (`keyed` or `flat`), required
fields, the entry count, and the rating breakdown. `schema_version` lets a
consumer notice when a schema changes. Planned-but-unsourced types are omitted;
`books.json` and `authors.json` are listed under `companions`. Regenerated on every build.

```json
{
  "name": "curios",
  "schema_version": 1,
  "base_url": "https://raw.githubusercontent.com/khalido/curios/refs/heads/main/dist/",
  "stats_url": "https://.../dist/stats.json",
  "datasets": {
    "clock": {
      "file": "clock-quotes.json",
      "url": "https://.../dist/clock-quotes.json",
      "shape": "keyed",
      "key": "HH:MM",
      "description": "Literary quotes that mention a time of day — for literary clocks.",
      "total_entries": 4676,
      "rating_breakdown": { "family": 1324, "unrated": 3352 },
      "fields": { "required": ["quote", "before", "…"], "text": "quote" }
    }
  },
  "companions": { "books": { "file": "books.json", "shape": "keyed", "key": "title" } }
}
```

## shared fields

Every entry, in every dataset, carries the same three fields — so a consumer
can treat any dataset uniformly:

- `source` — where the entry came from. Useful for filtering.
- `rating` — audience rating, an ordered scale: `kids` < `family` < `mature`,
  plus `unrated`. `kids` = young children (Bluey); `family` = general and teen
  content (~PG-13); `mature` = adults only; `unrated` = not yet graded (kept by
  default, not a danger signal). The usual filter is "drop `mature`"; a
  kids'-only consumer keeps just `kids`.
- `lang` — language code, currently always `"en"`.

Entries are **flat** — no `{meta, payload}` envelope. Shared fields and
type-specific fields sit side by side, so parsing stays trivial on constrained
consumers (Pi Pico and similar).

Each file below is type-homogeneous (`puzzles.json` is all puzzles), so the
content type is the filename — entries don't repeat it.

## clock-quotes.json — built

Literary quotes that mention a time of day, for [literary clocks](https://www.instructables.com/Literary-Clock-Made-From-E-reader/). Keyed `"HH:MM" → [entries]` — look up the current minute, pick an entry.

```json
{
  "17:30": [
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
  ]
}
```

`before + time_phrase + after` reconstructs `quote` — wrap `time_phrase` in
`<mark>` for highlighted rendering. `before`/`after` are `null` when the phrase
couldn't be located (rare). Both `clock-quotes.json` (`HH:MM`) and
`on-this-day.json` (`MM-DD`) are keyed objects; the remaining datasets are flat arrays.

## on-this-day.json — built

Historical, science, space, invention, and culture milestones for every calendar day. Keyed `"MM-DD" → [entries]` covering all **366 days** (including `02-29`), **732 entries** (2 per day), sorted chronologically by `year`. Every entry fits within 140 characters (max 134) and carries a canonical Wikipedia `source_url`.

- `year` — signed integer calendar year (`1969`, or negative for BCE such as `-763` → `763 BCE`). Consumers format as `1969 — <event>` (or `${Math.abs(year)} BCE — <event>` when `year < 0`); `event` never repeats the year or starts with "On this day".
- `category` — one of eight canonical buckets: `space`, `science`, `inventions`, `exploration`, `nature`, `culture`, `history`, `australia`.
- `source_url` — canonical Wikipedia article URL from Wikipedia's `feed/onthisday` API.

```json
{
  "07-20": [
    {
      "year": 1807,
      "event": "Napoleon patented Nicéphore Niépce's Pyréolophore, an internal combustion engine that powered a boat upstream on the river Saône.",
      "category": "inventions",
      "rating": "kids",
      "lang": "en",
      "source": "wikipedia-onthisday",
      "source_url": "https://en.wikipedia.org/wiki/Nic%C3%A9phore_Ni%C3%A9pce"
    },
    {
      "year": 1969,
      "event": "Apollo 11 landed on the Moon's Sea of Tranquility before Neil Armstrong and Buzz Aldrin walked on the surface.",
      "category": "space",
      "rating": "kids",
      "lang": "en",
      "source": "wikipedia-onthisday",
      "source_url": "https://en.wikipedia.org/wiki/Apollo_program"
    }
  ]
}
```

## tv-quotes.json — built

Quotes from TV shows. Flat array. `season` / `episode_title` are `null` when
the source doesn't pin the quote to an episode.

```json
[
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
]
```

## comic-quotes.json — built

Quotes from comic strips. Flat array. Most entries are multi-speaker exchanges
— the speaker labels are inline in `quote` (newline-separated), and `speaker`
is `null`; a single-speaker quote sets `speaker`. `date` is the strip's
publication date (ISO), `null` when the source doesn't give one.

```json
[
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
]
```

## movie-quotes.json — planned

Movie quotes. Flat array. Same shape as tv, with `movie` and optional `year`
in place of `show`/`season`/`episode_title`.

```json
[
  {
    "quote": "…",
    "speaker": "…",
    "movie": "…",
    "year": 1994,
    "rating": "family",
    "lang": "en",
    "source": "…"
  }
]
```

## book-quotes.json — built

General (non-time-keyed) verbatim public-domain book quotes — distinct from
`clock-quotes.json`. Flat array, **101 entries** (49 pre-1928 P.G. Wodehouse +
52 classics across 13 Project Gutenberg books). Optional `difficulty` (`easy` /
`medium` / `hard`), `year`, `tags`, and `source_url` support "guess the book"
consumers.

```json
[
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
]
```

## puzzles.json — built

Puzzles, riddles, and Fermi estimations. Flat array. **164 entries** (51 public-domain Gutenberg puzzles + 88 sourced classics + 25 Fermi estimation questions tagged `"fermi"`), all with verified `source_url` links. Longer puzzles use real `\n` newlines — render them as line breaks. Consumers with tight layouts (like 80 mm thermal receipts) can filter by `question.length <= 320` (162 of 164 fit).

- `category` — one of six canonical buckets: `logic`, `math`, `science`,
  `spatial`, `riddle`, `wordplay`. Filter on this.
- `difficulty` — `easy` < `medium` < `hard`. Independent of `rating`: a `kids`
  puzzle can be `hard`, a `family` one `easy`. Pick by audience *and* challenge.
- `tags` — **optional** array with the finer label (`trap`, `mystery`,
  `knights-knaves`, `lateral`, `anagram`, `geometry`, `probability`, …). Absent
  when there's nothing to add beyond the category.
- `hint` — **optional** in the schema, present on all 139 current entries: one
  short Socratic nudge (≤ 125 chars) that helps the solver think without giving
  the answer away.
- `answer` — **optional** in the schema (a consumer can print the `question` and
  reveal the `answer` separately), but every entry in the current pool ships one
  with a brief explanation of *why*.
- `attribution` — optional: a real originator when known (`Kahneman CRT`,
  `Conway`, `Smullyan`, `Monty Hall`), `classic` for folk puzzles, omitted when
  the puzzle is the curator's own.

`stats.json` carries `category_breakdown` and `difficulty_breakdown` for the pool.

```json
[
  {
    "question": "A bat and a ball cost $1.10 together. The bat costs $1.00 more than the ball. How much does the ball cost?",
    "hint": "If the ball were 10 cents, what would the bat cost — and what would both total?",
    "answer": "5 cents. At 10 cents, the bat would cost $1.10 and the pair would hit $1.20. With a 5-cent ball and a $1.05 bat, the gap is $1.00 and the total is $1.10. That intuition trap opens Daniel Kahneman's Cognitive Reflection Test.",
    "category": "math",
    "difficulty": "medium",
    "tags": ["trap"],
    "rating": "family",
    "lang": "en",
    "source": "curios-opus-4.7",
    "source_url": "https://en.wikipedia.org/wiki/Cognitive_reflection_test",
    "attribution": "Kahneman CRT"
  }
]
```

## facts.json — built

Short interesting facts. Flat array. Every entry carries a canonical `category` (`space`, `animals`, `ocean`, `body`, `science`, `inventions`, `history`, `words`, `australia`, `ai`) and a verified `source_url` to a primary or encyclopedic source. All entries fit within 140 characters (two 80 mm thermal receipt lines). `image` is optional.

```json
[
  {
    "fact": "A platypus shuts its eyes, ears, and nostrils underwater, tracking prey through 40,000 electric sensors in its bill.",
    "category": "animals",
    "rating": "kids",
    "lang": "en",
    "source": "australian-museum",
    "source_url": "https://australian.museum/learn/animals/mammals/platypus/"
  }
]
```

## ideas.json — built

Foundational polymath ideas — anchored in `math` (32) plus `computing` (14), `systems` (14), `physics` (10), `biology` (10), and `economics` (10). Flat array, **90 entries**, all with `summary` ≤ 140 chars and HTTP-verified human-made explainer links.

- `category` — canonical domain (`math`, `physics`, `computing`, `systems`, `biology`, `economics`).
- `difficulty` — `easy` < `medium` < `hard`, orthogonal to `rating`.
- `shows_up_in` — non-empty array of concrete cross-domain bridges.
- `socratic_prompt` — open-ended "how / why / what-if" question for breakfast-table discussion or Socratic chat tutoring.
- `try_it` — optional 2-minute physical or scrap-paper experiment.
- `explainer_title` / `explainer_type` (`interactive`, `video`, `article`) / `source_url` — curated explainer link.

```json
[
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
]
```

## stories.json, poems.json — built

Short stories and poems with their full text, for a Kindle book, a web page or a
read-aloud. Each file is a flat index, sorted by `slug`. The text is one XHTML
fragment per piece, at `path` (relative to `dist/`), styled by `reading.css`.

```json
{
  "slug": "the-ransom-of-red-chief",
  "title": "The Ransom of Red Chief",
  "author": "O. Henry",
  "died": 1910,
  "published": 1907,
  "category": "comedy",
  "tags": ["crime", "money", "childhood"],
  "rating": "family",
  "age_from": 11,
  "reading": "medium",
  "scary": 0,
  "content_notes": ["racial slurs", "comic violence", "kidnapping", "…"],
  "hook": "Two con men kidnap a wealthy Alabama man's ten-year-old son, only to…",
  "blurb": "Offered a bag of candy and a nice ride, the boy hits Bill in the eye with…",
  "words": 4151,
  "lang": "en",
  "source": "standard-ebooks",
  "source_url": "https://standardebooks.org/ebooks/o-henry/short-fiction",
  "free_in": "US",
  "path": "story/the-ransom-of-red-chief.xhtml"
}
```

| Field | Meaning |
| --- | --- |
| `slug` | permanent: never renamed or reused, so it's safe to remember what was sent |
| `category`, `tags` | one category, up to three tags |
| `age_from` | the age a strong reader can follow it. `reading` is how hard the language is, `scary` runs from 0 |
| `content_notes` | what a parent would want to know first |
| `hook` | one line, for a contents page |
| `blurb` | stories: 20 to 50 words to print before it. Doesn't give the ending away |
| `note`, `note_source_url` | poems, where there is one: a short true story to print after it |
| `text`, `lines` | poems: the plain text |
| `free_in` | `US` (public domain there) or `PK` (free in Pakistan; US status unclear) |
| `published`, `series`, `excerpt_of`, `translator`, `translated_from`, `title_original` | where known; `title_original` is in Roman letters |

Fragments parse as XML on their own. They have no title, scripts, pictures or
outside links. Headings inside a piece start at `h3`.

## classic-puzzles.json — built

Puzzles from old books with their original pictures. An index; the question and the answer are XHTML fragments in [`classic-puzzle/`](classic-puzzle/), styled by [`reading.css`](reading.css).

```json
{
  "slug": "the-six-sheep-pens",
  "title": "The Six Sheep-Pens",
  "author": "Henry Ernest Dudeney",
  "died": 1930,
  "book": "Amusements in Mathematics",
  "number": 205,
  "published": 1917,
  "category": "spatial",
  "tags": [
    "matches"
  ],
  "needs": [
    "matches"
  ],
  "difficulty": "easy",
  "rating": "kids",
  "age_from": 8,
  "content_notes": [],
  "hint": "Does a pen have to have four sides?",
  "checked": "Confirmed: a hexagon with three matches across makes six equal triangles from twelve matches, each match used whole.",
  "words": 83,
  "answer_words": 20,
  "images": [
    {
      "file": "classic-puzzle/images/the-six-sheep-pens-1.png",
      "in": "question",
      "alt": "Thirteen matches laid as a long box split into six equal pens side by side: three matches along the top, three along the bottom, and seven upright.",
      "width": 1160,
      "height": 458
    },
    {
      "file": "classic-puzzle/images/the-six-sheep-pens-answer-1.png",
      "in": "answer",
      "alt": "Twelve matches: six make a hexagon and six run from its corners to the centre, which makes six equal triangles.",
      "width": 525,
      "height": 474
    }
  ],
  "lang": "en",
  "source": "gutenberg",
  "source_url": "https://www.gutenberg.org/ebooks/16713",
  "free_in": "US",
  "path": "classic-puzzle/the-six-sheep-pens.xhtml",
  "answer_path": "classic-puzzle/the-six-sheep-pens-answer.xhtml"
}
```

- `path` and `answer_path`: the fragments, relative to `dist/`. Inside them, a picture's `src` is relative to the fragment: `images/<file>`.
- `images`: every picture, in order. `in` is `question` or `answer`. `alt` is the description, also in the fragment.
- `needs`: what to have to hand: `paper`, `coins`, `counters`, `matches`, `scissors`, `compasses`. Empty means nothing.
- `hint`: one line, at most 125 characters, never the answer.
- `checked`: how the answer was confirmed, or that it can't be. For us, not for print.
- `answer_note`: only on some. A line to print after the answer.
- `series`: only on some, such as `The Puzzle Club`.
- `category` and `difficulty` use the same words as `puzzles.json`. `number` is the puzzle's number in `book`.

## survival.json — built

Old survival advice beside what we'd do now. An index; each card is one finished XHTML fragment in [`survival/`](survival/), styled by [`reading.css`](reading.css).

```json
{
  "slug": "snake-bite",
  "title": "Snake bite: then and now",
  "hook": "What to do now, and the terrible advice of 1908.",
  "author": "Robert Baden-Powell",
  "died": 1941,
  "book": "Scouting for Boys",
  "published": 1908,
  "category": "safety",
  "tags": [
    "animals",
    "then-and-now"
  ],
  "needs": [],
  "rating": "family",
  "age_from": 8,
  "content_notes": [
    "dangerous old first aid, marked as history",
    "blood and cutting",
    "mentions alcohol"
  ],
  "old_advice": "dangerous",
  "sources": [
    {
      "name": "Healthdirect Australia, reviewed Oct 2024",
      "url": "https://www.healthdirect.gov.au/snake-bites",
      "read": "2027-01-02"
    }
  ],
  "checked": "The steps are from these pages.",
  "words": 420,
  "images": [
    {
      "file": "survival/images/snake-bite-drawing.png",
      "alt": "Get away, call an ambulance, keep still.",
      "by": "curios",
      "width": 1264,
      "height": 402
    }
  ],
  "lang": "en",
  "source": "gutenberg",
  "source_url": "https://www.gutenberg.org/ebooks/65993",
  "free_in": "US",
  "path": "survival/snake-bite.xhtml"
}
```

- **Show a card whole.** The old page is in `blockquote.old`, our words are in `div.ours`, and the order is part of the safety. Don't show the old page by itself.
- `old_advice` — `holds`, `dated` or `dangerous`. `dangerous` means its main advice is harmful, and it's marked as history. A `dated` page can still have a risky step in it. For `camp`, `safety` and anything `dangerous`, what to do now always comes first.
- `sources` — the current pages behind our advice, with the day we read each. Always there, and official, for `camp` and `safety`. Can be empty for the rest. `checked` says how we know it's right.
- `category` — `knots`, `finding-your-way`, `tracks`, `camp`, `safety`. `needs` is what to have ready.
- `quoted` — only there, and `true`, when the author is quoted in somebody else's book.
- `images` — `by` is `book` or `curios`. `hook` is a line for a contents page.
- The fragment has no title: add `title` above it. It uses `h3`, so give `title` an `h1` or `h2`.

## books.json — built

Not a quote dataset — Open Library + Wikipedia **metadata** enriching the books
behind the clock dataset, keyed by quote title (`books[quote.title]`). **1,496
entries** (~89.6% of clock-quote occurrences). Top books also carry short
`ko-voice` popover fields (**218 `blurb`s**, **56 Jev-vetted `tidbit`s**) and
`wikipedia_url`. Prompts live in `prompts/book-popover.md`; Jev rubric in
`decisions/popover.json`. See [`docs/enrichment.md`](../docs/enrichment.md).

```json
{
  "Slaughterhouse-Five": {
    "openlibrary_url": "https://openlibrary.org/works/OL98459W",
    "wikipedia_url": "https://en.wikipedia.org/wiki/Slaughterhouse-Five",
    "cover_url": "https://covers.openlibrary.org/b/id/12727001-L.jpg",
    "author": "Kurt Vonnegut",
    "first_publish_year": 1968,
    "first_sentence": "All this happened, more or less.",
    "blurb": "…",
    "tidbit": "…",
    "description": "…"
  }
}
```

## authors.json — built

Open Library + Wikipedia **metadata** for clock authors, keyed by author name
(`authors[quote.author]`). Covers **all 1,192 clock authors** (100% of clock-quote
occurrences), with `years`, `books_in_clock`, `wikipedia_url` (`938`),
`openlibrary_url` (`1,138`), `photo_url` (74.6% of quotes), plus short
`ko-voice` `blurb` (**734** entries, 77.6% of quotes) and Jev-vetted `tidbit`
(**399** entries) for quote-clock popovers (`prompts/author-popover.md`).

```json
{
  "John le Carré": {
    "name": "John le Carré",
    "quote_count": 10,
    "books_in_clock": ["Tinker, Tailor, Soldier, Spy"],
    "years": "1931–2020",
    "wikipedia_url": "https://en.wikipedia.org/wiki/John_le_Carr%C3%A9",
    "openlibrary_url": "https://openlibrary.org/authors/OL19015A",
    "photo_url": "https://…",
    "blurb": "English spy novelist (1931–2020) whose morally grey Cold War thrillers include The Spy Who Came in from the Cold and The Little Drummer Girl.",
    "tidbit": "Before writing full time, David Cornwell worked for both MI5 and MI6."
  }
}
```

## stats.json — built

Build report — per-dataset counts, coverage, and per-source breakdowns.
Regenerated on every build.
