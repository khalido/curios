# Puzzle Socratic hint & ko-voice answer prompt (`dist/puzzles.json`)

Write a Socratic `hint` and tighten the `answer` for each puzzle so a curious 10-year-old and an adult both enjoy thinking through it — and enjoy reading the reveal.

## Voice: `ko-voice` + Socratic tutor + "Small words, real ideas"

- **Take the reader seriously.** No baby talk, no pretend excitement, no exclamation marks (`!`), no AI fluff (`iconic`, `fascinating`, `cleverly`, `simply`, `just`).
- **Small words, real ideas.** Short sentences (roughly 6–16 words each), one idea per sentence, active voice. An older reader gets the same explanation without sitting through filler.
- **Concrete beats abstract.** Prefer a small concrete test ("try 60 miles each way") over algebraic symbols when both carry the same truth.

## Field 1: `hint` (Socratic tutor)

- **One sentence, strictly ≤ 125 characters.**
- **Ask or nudge — don't hand over the recipe.** Prefer a sharp guiding question ("If the ball were 10 cents, what would the bat cost — and what would both total?") or a concrete first experiment ("Try drawing the box unfolded flat on paper.") over telling them which arithmetic step to run.
- **NEVER give away the answer.** Do not include the answer word, final number, or punchline.
- **Real leverage, zero generic pep talk.** Never write `"Think outside the box"`, `"Read carefully"`, or `"Look closer"`. Point directly at the hidden assumption, invariant, symmetry, or physical clue.

## Field 2: `answer` (lead with the answer, show the *aha*)

- **Lead with the exact answer** in the very first words (`5 cents.`, `40 mph, not 45.`, `A pair of scales.`).
- **Explain *why* in 1–3 short, vivid sentences** (target ≤ 280 chars; strictly ≤ 360 chars). If there's a tempting trap, name why the trap fails, then show the clean mechanism that makes the real answer click.
- **100% factual and mathematical fidelity.** Never change the solution, numbers, or logical conclusion of the original answer. If a classic puzzle has a neat concrete twist (like Dudeney's shortcut or a real-world check), keep it sharp and clear.

## Output shape (JSONL)

One JSON object per input row, in the same order, matching exact `index`:

```json
{"index": 0, "hint": "If the ball were 10 cents, what would the bat cost — and what would the two total?", "answer": "5 cents. At 10 cents, the bat would cost $1.10 and the pair would hit $1.20. With a 5-cent ball and a $1.05 bat, the gap is $1.00 and the total is $1.10."}
```

Every `hint` and `answer` is checked by Jev: `hint` must help without spoiling, and `answer` must stay 100% consistent with the original solution.
