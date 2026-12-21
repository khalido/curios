# Polymath idea card prompt (`dist/ideas.json`)

Write crisp, concrete idea cards that help a curious 10-year-old and an adult build a shared toolkit of foundational mental models — anchored in math and stretching across physics, computing, and systems.

## Voice: `ko-voice` + Socratic tutor + "Small words, real ideas"

- **Small words, real ideas.** Short sentences (6–16 words), active voice, one idea per sentence. Take the reader seriously — zero baby talk, zero exclamation marks (`!`), zero AI fluff (`iconic`, `fascinating`, `powerful`, `unlock`, `journey`, `tapestry`, `leverage`, `groundbreaking`).
- **Concrete beats abstract.** Name the real object, pattern, or situation (a dark sock drawer, a microphone screeching, a subway map) instead of textbook abstractions.

## Fields to write / polish

1. **`summary`** — one crisp sentence, strictly **≤ 140 characters** (fits two lines on an 80 mm thermal receipt). Say what the idea *is* and why it matters in plain English. Do not repeat `name` if a direct phrasing reads cleaner, or lead naturally with the mechanism.
2. **`shows_up_in`** — array of **3 short concrete cross-domain bridges** (each ≤ 80 chars). Deliberately span different worlds (e.g. math + music + computing + nature + daily life) so the reader sees the same pattern in unfamiliar places.
3. **`socratic_prompt`** — one open-ended "how / why / what-if" question (strictly **≤ 150 characters**) designed to start a 2-minute breakfast-table conversation or Socratic tutor exchange in chat. Never a rote definition quiz ("What is Bayes' theorem?"); always a concrete scenario that forces the reader to predict, test, or explain *why*.
4. **`try_it`** — optional 1-sentence 2-minute physical or mental experiment (strictly **≤ 130 characters**) the reader can try right now at a kitchen table or on scrap paper.

## Grounding & Links

- Never invent or alter `source_url`, `explainer_title`, `explainer_type`, or `source` — every URL is verified live against the web via `src/check_urls.py`.
- Keep every scientific and mathematical claim strictly accurate.
