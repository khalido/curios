# classic puzzles

Puzzles from old books with their original pictures, a page or two each, for chota's Kindle edition: one a week, with a linked hint and the answer at the back. The reader copies the picture by hand, so it has to be clear.

30 so far, from Henry Dudeney's two books. How we choose anything here: [`curating.md`](curating.md).

Separate from `puzzles.json`, which chota's printed sheets pick from by order. That file already has 34 Dudeney puzzles as plain text. Don't pick the same ones here.

## how it fits together

- `sources/classic-puzzle/picks.json`: the books, and every puzzle we picked. Kept by hand.
- `src/fetch_classic_puzzles.py`: cuts the words from Gutenberg and the pictures from Internet Archive scans. Run it after a pick changes.
- `src/check_classic_puzzles.py`: solves the puzzles again, to check the book's answers.
- `src/classic_puzzles.py`: the build. Writes `dist/classic-puzzles.json` and `dist/classic-puzzle/`.

## adding a batch

1. Read the puzzles in full, with their pictures and answers. Choosing 20 took about 65.
2. Work each answer out, by code where it can be, and add a check to `check_classic_puzzles.py`.
3. Add the picks to `picks.json`, with the hint, `checked`, and each picture's `gutenberg` name and `alt`.
4. `fetch_classic_puzzles.py --place` finds each picture on the scanned page and fills in `page` and `box`. Look at any it marks CHECK: twice out of twice, the picture was on the page before or wider than expected. To try again, fix `page` and delete `box`.
5. Fetch, then look at every picture at full size. Add `ink`, `specks`, `wipe` or a close-up where it needs one.
6. Build, `--verify`, and read every question beside its hint and answer.
7. Give the batch to a fresh reader who hasn't seen the answers. They find the hints that mislead.

## pictures

Gutenberg's are 300 to 600 pixels wide. Tested on 2 Jan 2027 against a traced SVG and the Internet Archive's scan of the same page. The scan won: 1,000 to 1,900 pixels for most, with letters and clock hands sharp. Tracing only hardened Gutenberg's blur.

- `page` is the printed page and `box` is where on it, as fractions: left, top, right, bottom.
- `ink`: lower it where a reader has pencilled on the page. Somebody had drawn the solution on the Ravensdene plan.
- `specks`: clears dust from a plain diagram. Look at the result: set too high, it eats the "1"s.
- `wipe`: blanks a blot by position. `enlarge` is for a close-up.
- `not_ours`: pictures that Gutenberg's page puts under the wrong puzzle.

Three close-ups are our own crops of the book's drawing: the clock in *The Great Grangemoor Mystery*, the pieces in *The Broken Chessboard* and the plan in *The Landowner's Fences*. The words are never changed.

## choosing

Old-fashioned wording and manners are part of the charm, and KO likes them. Leave out old money, slurs and stereotypes, and anything that only works by cutting up the printed page. Read each one in full, with its picture.

Turned down for good: *The Seven Pigs* (Irish joke), *Robinson Crusoe's Table* (mocks Friday's English), *The Runaway Motor-Car* (cruel about a "village simpleton"), *The Ten Coins* (its answer counts 2,400 arrangements), *The Snail on the Flagstaff* (needs another puzzle's picture), *The Lion and the Man* (Christians thrown to lions for laughs), *Captain Longbow and the Bears* (a bear shot and impaled), *The Hat Puzzle* (its answer miscounts the hats), *A Chain Puzzle* (old money), *The Twelve Mince-Pies*, *The Nine Counters* and *The Frogs who would a-wooing go* (each leans on another puzzle), *The Riddle of the Tiled Hearth* (sends you to a page number).

Would have gone in, but for the scan: *The Nelson Column*. Its answer is on a page the scan leaves unnumbered (241), which can't be fetched by number.

Good ones for the next batch: *The Weaver's Puzzle* (14) and *The Nun's Puzzle* (11) and *Making a Flag* (77) from Canterbury; *The Banner Puzzle* (171), *The King and the Castles* (206), *The Nine Almonds* (229), *A Puzzle for Motorists* (252), *The Sixteen Sheep* (275), *The Languishing Maiden* (322) and *Placing Halfpennies* (429) from Amusements.

## checking answers

`checked` says how we know the answer is right, or that we can't. Worth knowing:

- *The Ambiguous Photograph* can't be proved. It rests on which side a lady's coat buttons, so `answer_note` says the custom still holds.
- *The Great Grangemoor Mystery*: the seconds hand is hard to tell from the cracks, so the hint says where it points.
- *The Game of Kayles*: Dudeney's winning moves are right, but his explanation misses one reply. `answer_note` covers it.
- *Crossing the Moat* hasn't been tried by us. It rests on a real effect that Dudeney cites a book for.
- *The Bun Puzzle*'s circles are printed about 3% out, so measuring them doesn't work. `answer_note` says so.

## other books to look at

On Gutenberg, not read yet: Lewis Carroll's *A Tangled Tale* (29042) and *The Game of Logic* (4763), *Minute Mysteries* (50603), Pearson's *Twentieth Century Standard Puzzle Book* (63884) and *Pictured Puzzles and Word Play* (67886), Rouse Ball's *Mathematical Recreations and Essays* (26839), *The Boy Mechanic* (12655).
