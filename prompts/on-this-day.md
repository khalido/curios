# On This Day prompt (`dist/on-this-day.json`)

Distill verified Wikipedia "On This Day" events into crisp, one-sentence items for a family brief (80 mm thermal receipt + wall kiosk).

## Goal

A curious parent and a 10-year-old read this at breakfast. Tell them what happened on this calendar date in one vivid, concrete sentence — something worth mentioning out loud. No dry Wikipedia bureaucracy, no marketing hype.

## Output shape (JSONL)

One JSON object per input row, in the same order, matching exact `date`, `year`, and `source_url`:

```json
{"date": "07-20", "year": 1969, "event": "Apollo 11 landed on the Moon, and Neil Armstrong became the first person to walk on its surface.", "category": "space", "rating": "kids", "source": "wikipedia-onthisday", "source_url": "https://en.wikipedia.org/wiki/Apollo_11"}
```

## Rules

- **One concrete sentence, strictly ≤ 140 characters** (fits two lines on an 80 mm thermal receipt alongside the year).
- **Do NOT start with `"On this day"` or repeat the year/date** — `year` is its own field and the consumer prints `1969 — <event>`.
- **Past tense, active voice, plain English.** Name the concrete thing, person, or place.
- **Zero banned AI fluff:** no `iconic`, `groundbreaking`, `historic milestone`, `forever changed`, `pioneering`, `tapestry`, `journey`, `leverage`, no exclamation marks (`!`).
- **`category`:** pick ONE canonical slug from:
  `space`, `science`, `inventions`, `exploration`, `nature`, `culture`, `history`, `australia`
- **`rating`:** `"kids"` if completely kid-accessible and upbeat; `"family"` if it touches heavier historical context (still family-safe).
- **Grounding:** EVERY fact in `event` MUST come directly from the row's provided Wikipedia `text` and `extract`. Never invent details, numbers, or quotes not present in the input. A Jev gate checks every rewritten `event` against the Wikipedia source.
