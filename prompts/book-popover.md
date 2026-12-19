# Book popover prompt (`dist/books.json`)

Write quote-clock popover copy (`blurb` + optional `tidbit`) from grounded Open Library / Wikipedia extracts.

## Goal

Someone just read a quote from this book on a literary clock and tapped it to see what the book is. Make them think *"oh, that sounds worth reading"* — like a sharp, well-read friend pitching a book in two sentences over coffee. Not a Wikipedia lead, not back-cover publisher hype.

## Output shape (JSONL)

One JSON object per input row, in the same order, matching the exact input `title`:

```json
{"title": "<exact input title>", "blurb": "<1-2 sentences, <=185 chars>", "tidbit": "<1 sentence <=140 chars, or null>"}
```

## Rules for `blurb`

- **Lead with the hook and vibe, not metadata.** Never start with `"A 1996 novel by..."` or `"Published in..."`. Jump straight into the setup, tone, or why it's fun/sharp/strange/worth reading.
- **Skip dry publication stubs:** if the provided extract only states the publisher, year, or page count with no real plot or premise (and you don't know the book well), set `blurb` to `null` rather than writing filler. An empty field beats `"A 1991 novel published by HarperCollins."`
- **Slight, honest opinion is welcome** when it fits the book (e.g. `"Fast, funny Discworld caper..."`, `"Bleak, tight, and still the book people quote in every argument"`, `"Weird, quiet Japanese surrealism"`). Don't over-praise weak or unfamiliar books — if the extract is thin, stay plain and concrete.
- **Readable by a curious parent and a 12-year-old.** Short, direct sentences. Concrete details over vague themes.
- **Strictly ≤ 185 characters.**
- **Banned words and patterns:** `masterpiece`, `acclaimed`, `beloved`, `renowned`, `celebrated`, `iconic`, `seminal`, `tour de force`, `page-turner`, `captivating`, `unforgettable`, `compelling`, `delves into`, `explores themes of`, `tapestry`, `journey`, `leverage`, exclamation marks (`!`).

## Rules for `tidbit`

- **High bar — set to `null` unless there is a genuinely cool hook** that makes someone smile or want to pick up the book. Having `null` on half the books is good; filler trivia ruins popovers.
- **Good `tidbit`s:** surprising real-world origin, how the book almost didn't happen, a strange constraint, a word/concept it introduced, or a vivid behind-the-scenes detail (e.g. *"Stephen King threw the first three pages in the trash; his wife Tabitha fished them out and told him to keep going."*).
- **Bad `tidbit`s — return `null` instead:**
  - Bestseller rankings (`"Debuted at #3 on the NYT list"`)
  - Copies sold (`"Sold over 10 million copies"`) unless truly astonishing and paired with a twist
  - Award nominations / shortlists / prize lists
  - Release-date or signing-tour quirks, chapter formatting, or generic `"Adapted into a movie in 2012"`
- **Strictly ≤ 140 characters.**

## Grounding

- **`blurb`:** ground plot details in the provided `wiki_extract`, `ol_description`, `first_publish_year`, and `first_sentence`. For well-known books, you may add honest tone/vibe framing (*"fast, funny caper"*, *"great first Pratchett"*, *"bleak, razor-sharp dystopia"*) — never invent plot events, and for obscure titles you don't recognize, stick strictly to the extract.
- **`tidbit`:** EVERY concrete claim MUST come directly from the row's provided text. Never invent trivia outside the extract. A decision model (`decisions/popover.json`) checks every `tidbit` for both `grounded` and `cool_hook`, and checks every `blurb` for `inviting_blurb`.
