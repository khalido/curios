# stories and poems to read

Short stories and poems for chota's Kindle sends: a story or two and a poem, readable by anyone from 10 to 80.

> **Status (2 Jan 2027): built.** KO's picks are in, and `dist/stories.json` and `dist/poems.json` carry them with full text. Not yet tried on a real Kindle.

## how it fits together

1. `sources/story/picks.json` and `sources/poem/picks.json` list the picks. Each one says where its text lives. A `category` here was set by hand and wins over the model's.
2. `src/fetch_texts.py` downloads them and writes one clean XHTML fragment per piece in `sources/<kind>/text/`, plus `texts.json`. Poems also carry plain `text`. Downloads are cached in `.cache/reading`.
3. `src/rate_texts.py` has two models read every piece in full and writes `sources/<kind>/ratings.json`. `--report` lists what a person should look at.
4. `src/tag_texts.py` has Jev suggest a category and tags, into `sources/<kind>/tags.json`.
5. `src/blurb_stories.py` writes the blurb printed before a story, `src/note_poems.py` the note printed after a poem.
6. `src/build.py` runs `src/reading.py`, which joins all that into `dist/`. It only reads what's committed, and fails on a piece with no rating or tags, or a blurb with a problem.

`src/translations.py` lists our own translations and flags stale ones.

## how the texts are stored

One XHTML file per piece, with everything about the piece in JSON beside it. An EPUB is zipped XHTML, and Amazon converts that for the Kindle, so the piece goes in unchanged. The same file works on a web page, and plain text can always be made from it. Markdown would lose the letters, telegrams, verse indents and small print the originals have.

| Source | Arrives as | What the fetcher does |
| --- | --- | --- |
| Standard Ebooks | XHTML, one file per story, at a pinned commit | cuts out the piece and keeps its markup |
| Project Gutenberg | plain text, not pinned | cuts from the pick's `first` line to its `last`, then rebuilds paragraphs, italics, verse and breaks |
| Wikisource | HTML, at a pinned revision | reads it only when every scanned page has been proofread twice. A page with no scan needs `compared_with`, another copy it matches word for word. For *Sultana's Dream*, the only one, that is the Penn Libraries page Wikisource copied, so a slip of Penn's would pass: nobody has checked it against a 1905 printing |
| our translations | markdown in `sources/story/<author>/`, original beside it | converts to XHTML with linked notes |

The fragments are committed, and the build copies them to `dist/`. That keeps the offline-build rule, and fixes the Gutenberg texts, which can change under us.

**The words stay as written** (KO, 2 Jan 2027). No swapping or softening old words, old slurs included: `content_notes` says when there are some. Period spelling stays too. `fixes` in `picks.json` is only for scanning slips, checked against another copy.

Standard Ebooks asks bots to stay off its site's text and download pages, so the fetcher only reads its public git repos. With Gutenberg, a wrong match stops the run. Still check a new poem's line count against a known copy: it can be fetched cleanly and be the wrong one, or half of it.

## copyright

KO's rule: a piece has to be in the US public domain, or free in Pakistan. Australia's rule isn't used.

- **US:** first published in 1931 or earlier, or never renewed. This is what Standard Ebooks and Gutenberg check. `free_in` is `US`.
- **Pakistan:** the author's life plus 50 years, counted from the next 1 January (Copyright Ordinance 1962, s.18). Translators count too. A piece that is only free there has `free_in: "PK"`, such as the Manto stories, whose US status is unclear.

## categories and tags

Each piece has one category and up to three tags, from the fixed pool in `decisions/reading-tags.json`. Jev gives every option a probability and all of them are stored, so the cutoffs can move without asking again. `pick_category` and `pick_tags` in `src/reading.py` are the only places that turn probabilities into answers.

The category and tag questions are tracked separately, so adding a tag doesn't ask for the categories again. When the top two categories are close, `--report` lists the piece: set its `category` by hand in `picks.json`. `tags` can be set by hand there too.

Tags answer "something funny" or "something spooky". Length isn't a tag, because `words` and `lines` already say it. `twist` has its own higher cutoff: at the usual one, Jev gave it to any neat ending.

`age_from` is a floor, the age a strong reader can follow it. Google's Gemini Neon thought many love poems and sonnets land better two or three years later than it says.

## ratings

- `rating` is the repo's usual `kids` / `family` / `mature`. `age_from` is a rough guide: most stories landed on 10 or 11, probably because the prompt names a 10-year-old.
- `slurs` are quoted from the text, and checked to really be in it. `stereotypes` are the model's reading, so check them. To overrule either, or `rating`, `age_from` or `hook`, set it in `picks.json`: a rerun never touches that.
- Every rating, tag, blurb and note stores a hash (`text`) of the fragment it was made from. The build says when one is out of date. `content_notes` is what a parent would want to know first.
- `jev` holds the second model's probabilities. It reads comic peril as frightening (a boy eaten by a lion, in Belloc), so treat a disagreement as "have a look", not as a no.

Left out on purpose: Poe's *The Gold-Bug* (slurs throughout) and Doyle's *The Dancing Men* (can't be followed without its pictures).

Cut early on 2 Jan 2027 after Gemini Neon's review, with KO's OK: *The Young Immigrunts*, *How the Camel Got His Hump*, *The Celestial Omnibus*, *Project Mastodon*, and four long poems (*The Forsaken Merman*, *A Song About Myself*, *The King's Breakfast*, *The Wreck of the Hesperus*). Neon also suggested Hughes Mearns's *Antigonish*, but Gutenberg doesn't have it.

Science fiction added on 2 Jan 2027, eight stories, after reading 26 in full. The magazine ones are free because nobody renewed them: Gutenberg and Standard Ebooks check that. Printer's errors in the magazine stay ("sixth months" in *The Big Trip Up Yonder*, "winding lamp" for "ramp" in *The Holes Around Mars*). Left out: Vonnegut's *2 B R 0 2 B* (murder and suicide), Leiber's *A Bad Day for Sales* (burnt bodies after a nuclear strike), Laumer's *Doorstep* (an alien child is killed), MacLean's *The Carnivore* (good, but 13+), and several that were only slight.

Four more the same day for teenagers who like *The Hunger Games* and *Stranger Things*, after reading 13: *The Hanging Stranger* (`mature`, 14+, for its violence), *The Night Wire*, *From Beyond* and *Tony and the Beetles*. H. F. Arnold's `died` is `null` on purpose: the 1963 date found online belongs to another Henry Arnold, and [the blog that made the match has withdrawn it](https://tellersofweirdtales.blogspot.com/2018/12/hf-arnold-1902-1963.html). "partly turned, away" in *The Hanging Stranger* is as Standard Ebooks has it. Good but left out: *Second Variety* (long, bloody, 14+). Hugo Gernsback has only a novel on Gutenberg.

## blurbs

`blurb` is 20 to 50 words printed before a story, to make someone want to read it. It sets up the trouble and stops, and never hints that there is a twist. Jev checks each one for spoilers and for anything the story doesn't say. A flag that a person has read and allowed is kept in `accepted`. `hook` is a single line for a contents page. Prompt: `prompts/story-blurb.md`.

## poem notes

A paragraph or two after the poem, in KO's voice, with a story about that poem rather than the poet's life. The model gets the poem and a Wikipedia article (the poem's, or its book's or poet's), and has to quote the article for every fact. With no article, the note can only be about the poem's own words. The script checks that each quote is really there. Then Gemini Helium reads the whole note against the poem and the article and lists anything they don't back. (Jev did this first, and flagged 54 good notes. Helium caught all 20 errors planted to test it.) A note with open `problems` stays out of the build; to allow one, move the problem to `accepted`. `--recheck` checks notes again after an edit by hand. Prompt: `prompts/poem-note.md`.

## our translations

Good existing English comes first. When there is none, the original is stored and we translate it: `<slug>.ur.md` (original, with its page revision), `<slug>.en.md` (ours) and `<slug>.check.md` (another model's comparison of the two).

`prompts/translate.md` has the rules for any language. `prompts/translate-urdu.md` adds the ones for Urdu, mostly learned from mistakes in our own drafts. Another language gets its own file when its first story is translated, as `translate-japanese.md` did.

Urdu says a lot in few short words, and much of its humour is in how a thing is said (KO). So the Urdu prompt has a section on it, "The charm of it": short stays short, and the smile has to land somewhere, even if not on the same word. `translator_notes` records every joke that was lost or swapped.

Each story gets two passes by Claude Sonnet, a draft and then an edit that reads it as English first and checks it against the original second. Gemini Neon then compares it with the original, and a person decides what to take.

Tested on 2 Jan 2027 on 30 paragraphs of *The Dog of Titwal*, one run each, with Gemini Neon comparing old and new prompts blind: Sonnet made fewer errors with the new prompt (13 against 16), Gemini Helium more (20 against 17). So draft with a strong Claude model, not the bulk one. Both models misread Punjabi verse.

The English file's frontmatter records the model, the prompt and the prompt's version, so a translation can be redone when either gets better. `uv run python src/translations.py` lists any whose prompt or original has changed since.

Wanted, best first. All are free in Pakistan; the column says whether they are in the US too.

| Story | From | About | US | Original |
| --- | --- | --- | --- | --- |
| Idgah (ईदगाह) | Premchand, Hindi | A poor boy goes to the Eid fair with three paise while his friends have far more. | no | [source](https://hi.wikisource.org/w/index.php?oldid=388240) |
| Pagla Dashu (পাগলা দাশু) | Sukumar Ray, Bengali | Classmates cannot resist peeking into the mysterious box their oddest schoolmate carries about. | yes | [source](https://bn.wikisource.org/w/index.php?oldid=1716715) |
| My Elder Brother (बड़े भाई साहब) | Premchand, Hindi | A boy who breezes through exams is lectured by a big brother who keeps failing them. | unclear | [source](https://hi.wikisource.org/w/index.php?oldid=383920) |
| The Pink-Pearl Kaftan (Pembe İncili Kaftan) | Ömer Seyfettin, Turkish | A proud private citizen agrees to carry the Sultan's embassy to a feared Shah, on his own terms. | yes | [source](https://tr.wikisource.org/w/index.php?oldid=173155) |
| Village Opera (社戲) | Lu Xun, Chinese | A man remembers a boyhood night going by boat to watch an opera with village friends. | yes | [source](https://zh.wikisource.org/w/index.php?oldid=10605419) |
| Buying Mittens (手袋を買いに) | Niimi Nankichi, Japanese | A fox cub goes to town alone to buy mittens. | unclear | [source](https://www.aozora.gr.jp/cards/000121/files/637_13341.html) |
| The Merchant and the Parrot (طوطی و بازرگان) | Rumi, Persian | A caged parrot asks its travelling owner to carry a message to the parrots of India. | yes | [source](https://fa.wikisource.org/w/index.php?oldid=158288) |
| The Monkey and the Tortoise (باب القرد والغيلم) | Ibn al-Muqaffa (Kalila wa-Dimna), Arabic | A tortoise's friendship with an old monkey is tested by trouble at home. | yes | [source](https://ar.wikisource.org/w/index.php?oldid=231360) |
| Save Me from My Friends (مجھے میرے دوستوں سے بچاؤ) | Sajjad Haider Yildirim, Urdu | A writer lists the well-meaning friends who will not let him get any work done. | unclear | [source](https://ur.wikisource.org/w/index.php?oldid=3127) |

Premchand also wrote in Urdu, so look for his own Urdu *Idgah* before using the Hindi. Word counts, dates and parent notes weren't all checked: read the whole original first.

## what chota can rely on

Agreed with chota on 2 Jan 2027, and true of `dist/` now.

- **Slugs are permanent.** Never renamed or reused: chota uses them to avoid sending a piece twice.
- **Fragments stand alone.** Each parses as XML alone (no `&nbsp;`, every tag closed), with no `epub:` attributes, scripts, no outside links, no pictures, and no title: chota writes the heading and byline. Translation notes link within the piece, with ids that start with its slug, so two pieces can share a file. Section headings inside a story stay, from `h3` down: chota uses `h1` and `h2`.
- **Every index row with a `path` has its file, and every file has a row.** `build.py --verify` checks this and the markup rules above. Ten of them passed EPUBCheck in chota's test book.
- **`published` can be missing.** It's the year a piece first came out anywhere, newspapers and magazines included. Two models had to agree on it, or a person looked it up; all 22 agreed years that were spot-checked were right. Where no source was good enough, it's left out.

## for the Kindle book

Amazon accepts EPUB by email: up to 50 MB and 25 attachments, from as many as 15 approved sender addresses (Amazon help: [formats](https://digprjsurvey.amazon.com/csad/help/node/G5WYD9SAF7PGXRNA), [limits](https://digprjsurvey.amazon.com/csad/help/node/G7NECT4B4ZWHQ8WV)). Not yet tried on a real Kindle. `src/reading.css` styles verse, letters, signs and notes (classes it leaves out need nothing); only the heading, byline and contents page are chota's.
