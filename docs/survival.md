# survival

Old survival advice beside what we'd do now, for chota's Kindle edition. One card for each skill: a passage from an old book, word for word with its pictures, and a few lines of ours. 10 so far. How we choose anything here: [`curating.md`](curating.md).

## how it fits together

- `sources/survival/picks.json`: the books, and every card. Kept by hand, including what we turned down and why.
- `sources/survival/cards/<slug>.xhtml`: our words, in the order they're read. `<blockquote class="old" />` is where the old page goes.
- `sources/survival/drawings/<slug>.svg`: our drawings. Edit the SVG by hand.
- `src/fetch_survival.py`: cuts the old words and pictures from Gutenberg, and turns the drawings into pictures. Run it after a pick or a drawing changes.
- `src/survival.py`: the build. Writes `dist/survival.json` and `dist/survival/`.

## order matters

Each card ships as one finished file, so nobody can print the 1908 snake bite advice without ours in front of it. `old_advice` says how the old page stands up:

| `old_advice` | Means | Where ours goes |
| --- | --- | --- |
| `holds` | still right | after, but first for `camp` and `safety` |
| `dated` | some of it has changed, and a step may be risky | the same |
| `dangerous` | its main advice is harmful | always first, and the old page is marked as history |

`build.py --verify` fails if a `camp`, `safety` or `dangerous` card puts the old page before our steps or has no source, or if a `dangerous` page isn't marked. It can't tell whether a source is official: that's on us.

## adding a card

1. Read the same skill in all the books. Pick one passage of 100 to 500 words.
2. Add the pick, with the first and last words of the passage. The fetcher stops if the first words aren't in the book exactly once.
3. Read a current official page for anything that could hurt a reader: a health service, fire service or police, not a blog. Put it in `sources` with the date you read it. Where countries disagree, say so.
4. Write the card. Short words, and one thing to do in each line.
5. Draw something only if a reader would get it wrong without it.
6. Give it to a fresh reader as a ten-year-old who takes things literally. They found ten problems in the first ten cards. "Feel that it's cool" would have put a hand in the ashes, and "see card 6" means nothing in a card that stands alone.
7. Read the official pages again about once a year, and change `read`.

## drawings

Plain black lines on white, a few labels, no grey. They look nothing like the old engravings, so a reader can tell whose is whose. Six cards have one. The bowline, reef knot, river and rabbit don't, because the old pictures do the job.

The book pictures are Gutenberg's, about 500 pixels wide. [`classic-puzzles.md`](classic-puzzles.md#pictures) explains how to cut sharper ones from page scans, if these look soft on a Kindle.

## next

- Frostbite, burns, and finding north by the stars. The books are read. The frostbite passage in the 1911 handbook says to rub it with snow, so it's `dangerous`. Seton's star distances are wrong, and the southern half of the world needs the Southern Cross.
- Nobody has tied the knots, built the shelter or tried the bow drill from these cards yet.
- Leave out page 188 to 190 of the 1911 handbook, which has a slur about Aboriginal Australians beside the tracks.
