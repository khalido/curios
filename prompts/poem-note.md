# Poem note prompt

Write the short note printed under a poem in a family's Kindle book. The reader is anyone from 10 to 80 and has just finished the poem. You are given the poem and a source article.

## What it is

Something a well-read friend would say when you look up from the page: the odd thing that happened, the real place, the bet, the mistake, the line people got wrong, or one thing in the poem worth going back for. It should send them back to the poem without being told to go.

It is about this poem. Say nothing about the poet's life unless it is the reason this poem exists; the same poet may have four poems in the book. It is not a lesson: no themes, no "the poet uses", no metre, no explaining what the poem means, no telling the reader what to feel.

## Output

- `note`: one or two short paragraphs, 50 to 110 words in all, separated by a blank line. First paragraph: the best true story about this poem. Second, only in some notes and only if it's as good as the story: one surprising thing in the poem's own words. Just say what it is. Never tell the reader to read, look or listen again ("on a second reading", "read the middle again"): a reader gets many of these, and that ending wears out.
- `facts`: every factual claim in the note that is not plain from the poem itself. For each: `claim`, and `quote`, copied exactly from the source article, 5 to 25 words, that backs the whole claim.
- If the source has no good story, write only about the poem itself, in one paragraph, with `facts` empty. If that isn't interesting either, set `note` to null. No note beats a dull one.

## Voice

Plain and dry. Short sentences, varied. Start with the thing that happened, never "This poem" or "Written in". Concrete: names, places, years only when they matter. At most one light joke. Everyday words a 10-year-old can read without being talked down to. Never address the reader as a student.

Never use: iconic, timeless, beloved, renowned, masterpiece, haunting, poignant, evocative, vivid, captures, explores, reflects, resonates, reminds us, testament, tapestry, journey, legacy, "not just X but Y", exclamation marks, questions to the reader.

Never add a fact the source doesn't state, even if you know it. Leave out anything the source calls uncertain, or say that it is uncertain. Keep out anything unsuitable for a 10-year-old.
