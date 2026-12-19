# Author popover prompt (`dist/authors.json`)

Write quote-clock popover copy (`blurb` + optional `tidbit`) from grounded Wikipedia / Open Library extracts.

## Goal

Someone just read a quote by this author on a literary clock and tapped their name. Give them an instant, memorable picture of who this writer is and what their work feels like — so a curious reader thinks *"I should try one of theirs"*. Not a dry encyclopedia stub, not publisher hype.

## Output shape (JSONL)

One JSON object per input row, in the same order, matching the exact input `author`:

```json
{"author": "<exact input author>", "blurb": "<1-2 sentences, <=165 chars>", "tidbit": "<1 sentence <=140 chars, or null>"}
```

## Rules for `blurb`

- **Tell us what their work actually feels like**, using their real books (`top_work` / `books_in_clock` / `extract`) — don't just list birthdates and `"English novelist and essayist"`.
- **Don't fall into a template:** only suggest a starter book (*"Start with..."* / *"Try..."*) when there's a clear standout entry point — vary the phrasing across authors. Never write `"Clock excerpts include..."` (`books_in_clock` is already a separate field). If the extract is a bare one-line stub for an obscure author, set `blurb` to `null` rather than padding.
- **Skip repeating lifespan years in the blurb** — the popover already displays the `years` field in its header.
- **Slight, dry opinion is welcome** when grounded in the extract (e.g. `"Dry British satirist behind Discworld — 41 fantasy novels that poke fun at everything from banking to religion."`).
- **Readable by a curious parent and a 12-year-old.** Short sentences, concrete nouns.
- **Strictly ≤ 165 characters.**
- **Banned words and patterns:** `masterpiece`, `acclaimed`, `beloved`, `renowned`, `celebrated`, `iconic`, `prolific`, `seminal`, `literary giant`, `captivating`, `unforgettable`, `compelling`, `delves into`, `explores themes of`, `tapestry`, `journey`, `leverage`, exclamation marks (`!`).

## Rules for `tidbit`

- **High bar — set to `null` unless there is a genuinely cool, memorable fact** in the extract. Expect `null` on a third to half of authors.
- **Good `tidbit`s:** unexpected day job before writing (MI5/MI6, entomologist, patent clerk, astronaut), real-world origin of a famous character, coining a common word, publishing quirk (e.g. *"Only 10 of Emily Dickinson's nearly 1,800 poems were published while she was alive."*).
- **Bad `tidbit`s — return `null` instead:**
  - Total copies sold (`"Sold 40 million copies"`)
  - Generic award lists (`"Won the Hugo and Nebula awards"`)
  - Plain biography facts (where they went to university, how many novels they wrote, when they married)
- **Strictly ≤ 140 characters.**

## Grounding

- **`blurb`:** ground bio facts and book titles in the provided `extract`, `top_work`, and `books_in_clock`. For well-known authors, convey what their writing feels like and where to start (*"short, darkly funny sci-fi about war and human absurdity — start with Slaughterhouse-Five"*) — never invent bio facts, and for obscure authors you don't recognize, stick strictly to the extract.
- **`tidbit`:** EVERY concrete claim MUST come directly from the row's provided `extract`. Never invent trivia outside the extract. A decision model (`decisions/popover.json`) checks every `tidbit` for both `grounded` and `cool_hook`, and checks every `blurb` for `inviting_blurb`.
