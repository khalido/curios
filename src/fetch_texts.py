"""Fetch the short stories and poems picked in `sources/{story,poem}/picks.json`.

Out-of-band helper, not part of the build core. Each pick says where its text
lives, in one of four places:

  - Standard Ebooks: one file in the book's public git repo, at a pinned commit.
    Their site asks bots to stay off its download and text pages, so this never
    touches them.
  - Project Gutenberg: a plain-text book, cut between the piece's exact `first`
    and `last` lines.
  - `wikisource`: a page title on English Wikisource, with its `revision`. Only for a piece neither of
    the others has, and only from a scan that has been proofread twice. A page with no scan needs
    `compared_with`: the address of another copy it matches, word for word.
  - `translation`: our own English, in markdown beside its original under
    `sources/story/`. See `translations.py`.

Writes `sources/<kind>/text/<slug>.xhtml` (a clean fragment, ready to drop into
an EPUB chapter) and `sources/<kind>/texts.json` (every pick's metadata, plus
word count; poems also carry plain `text`). Both are committed, and are what the
build reads. Files of pieces no longer picked are deleted. Nothing is dropped quietly: a pick that can't
be found stops the run.

Usage:
    uv run python src/fetch_texts.py
    uv run python src/fetch_texts.py --only poem
    uv run python src/fetch_texts.py --out /tmp/reading   # look before you overwrite
"""

import argparse
import html
import itertools
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import httpx

import translations
from common import ROOT, SOURCES_DIR, write_json
from reading import KINDS

UA = "curios/1.0 (+https://github.com/khalido/curios)"
SE_RAW = "https://raw.githubusercontent.com/standardebooks/{repo}/{commit}/src/epub/text/{file}"
SE_PAGE = "https://standardebooks.org/ebooks/"
CACHE = ROOT / ".cache" / "reading"  # delete it to fetch afresh
PG_TXT = "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt"

WIKISOURCE = "https://en.wikisource.org/w/api.php?action=parse&prop=text&format=json&formatversion=2&oldid={}"

XHTML = "{http://www.w3.org/1999/xhtml}"
EPUB_TYPE = "{http://www.idpf.org/2007/ops}type"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
HEADINGS = {"h2", "h3", "h4", "h5", "hgroup"}
BLOCKS = {"p", "div", "section", "article", "blockquote", "header", "footer", "li", "hgroup", "h2", "h3", "h4", "br"}


def download(url: str, cache: Path = CACHE) -> Path:
    """Download once into `cache`, and say where it is."""
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / re.sub(r"[^\w.-]+", "_", url.split("://", 1)[1])
    if not dest.exists():
        # httpx, not urllib: macOS's own root list is missing Gutenberg's.
        resp = httpx.get(url, headers={"User-Agent": UA}, timeout=45, follow_redirects=True)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return dest


def fetch(url: str, cache: Path = CACHE) -> str:
    return download(url, cache).read_text(encoding="utf-8-sig").replace("\r\n", "\n")


# --- Standard Ebooks ---------------------------------------------------------


def _is(el: ET.Element, *words: str) -> bool:
    return any(w in el.get(EPUB_TYPE, "") for w in words)


def _drop(parent: ET.Element, child: ET.Element) -> None:
    """Remove `child` but keep the text that follows it."""
    i = list(parent).index(child)
    if child.tail:
        if i:
            parent[i - 1].tail = (parent[i - 1].tail or "") + child.tail
        else:
            parent.text = (parent.text or "") + child.tail
    parent.remove(child)


def _only(hits: list[ET.Element], pick: dict) -> ET.Element:
    if len(hits) != 1:
        sys.exit(f"FAIL: {pick['slug']}: {len(hits)} matches in {pick['file']}")
    return hits[0]


def _first_line(el: ET.Element) -> str:
    span = el.find(f".//{XHTML}span")
    return "" if span is None else "".join(span.itertext()).strip()


def _find_piece(root: ET.Element, pick: dict) -> ET.Element:
    if "id" in pick:
        return _only([e for e in root.iter() if e.get("id") == pick["id"]], pick)
    # A poem quoted inside a chapter has no id, and pictures or dialogue can
    # split it into blocks. `parts` gives the first line of each block.
    poems = [e for e in root.iter() if _is(e, "z3998:poem", "z3998:song")]
    joined = ET.Element(f"{XHTML}div", {EPUB_TYPE: "z3998:poem"})
    for first in pick["parts"]:
        joined.extend(_only([e for e in poems if _first_line(e) == first], pick))
    return joined


def _clean(el: ET.Element, picture_text: list[str]) -> int:
    """Strip titles, notes and pictures in place, and turn `epub:type` into
    plain class names so letters, verses and signs can still be styled. A
    picture of words the story needs is replaced by the next `picture_text`.
    Returns how many pictures were dropped with nothing in their place."""
    dropped, said = 0, list(picture_text)
    is_poem = _is(el, "z3998:poem", "z3998:song")

    def walk(parent: ET.Element) -> None:
        nonlocal dropped
        for child in list(parent):
            tag = child.tag.removeprefix(XHTML)
            if tag in ("figure", "img"):
                if said:
                    child.clear()
                    child.tag, child.text = "p", said.pop(0)
                    child.set(EPUB_TYPE, "inscription")
                else:
                    dropped += 1
                    _drop(parent, child)
            elif (
                _is(child, "noteref")
                or (parent is el and tag == "header" and is_poem)
                or (tag in HEADINGS and (parent is el or parent.tag == f"{XHTML}header"))
            ):
                _drop(parent, child)
            else:
                walk(child)

    walk(el)
    for e in el.iter():
        e.tag = e.tag.removeprefix(XHTML)
        classes = e.get("class", "").split()
        classes += [t.split(":")[-1].replace(".", "-") for t in e.get(EPUB_TYPE, "").split()]
        lang = e.get(XML_LANG)
        e.attrib.clear()
        if classes:
            e.set("class", " ".join(dict.fromkeys(classes)))
        if lang:
            e.set("lang", lang)
    return dropped


def _poem_lines(el: ET.Element) -> str:
    """Plain text of a cleaned poem: a blank line between stanzas, two spaces
    per indent level. Lines end at `<br/>`, however deep the italics go."""

    def walk(e: ET.Element, lines: list[list]) -> None:
        for c in e.get("class", "").split():
            if re.fullmatch(r"i\d", c):
                lines[-1][0] = int(c[1:])
        lines[-1][1] += e.text or ""
        for child in e:
            if child.tag == "br":
                lines.append([0, ""])
            else:
                walk(child, lines)
            lines[-1][1] += child.tail or ""

    stanzas = []
    for p in (e for e in el.iter() if e.tag == "p" or e.tag in HEADINGS):  # headings: section numerals
        lines = [[0, ""]]
        walk(p, lines)
        stanzas.append("\n".join("  " * level + " ".join(s.split()) for level, s in lines if s.strip()))
    return "\n\n".join(s for s in stanzas if s)


def from_standard_ebooks(pick: dict, cache: Path) -> tuple[str, str, int]:
    root = ET.fromstring(fetch(SE_RAW.format(**pick), cache))
    el = _find_piece(root, pick)
    pictures = _clean(el, pick.get("picture_text", []))
    el.tail = None
    el.tag = "div"
    # `<time>` is only valid with a `datetime` or bare text, and nothing styles it.
    markup = re.sub(r"</?time\b[^>]*>", "", ET.tostring(el, encoding="unicode"))
    if pick["kind"] == "poem":
        text = _poem_lines(el)
        whole = "".join("".join(el.itertext()).split())
        if "".join(text.split()) != whole:
            sys.exit(f"FAIL: {pick['slug']}: plain text is missing part of the poem")
        return markup, text, pictures
    for e in el.iter():  # so words either side of a tag boundary don't join up
        if e.tag in BLOCKS:
            e.tail = " " + (e.tail or "")
    return markup, " ".join("".join(el.itertext()).split()), pictures


# --- Project Gutenberg -------------------------------------------------------


def typeset(text: str) -> str:
    """Curly quotes and real dashes, to match the Standard Ebooks texts, and
    lines the printed page had to wrap put back together."""
    text = re.sub(r"(\S.{29,})\n {7,}(?=[a-z])", r"\1 ", text)
    # Dashes first, so a quote after one is seen to open or close by what follows it.
    text = re.sub(r" ?-{2,} ?(?=[^\s-])| ?-{2,}$", "—", text, flags=re.MULTILINE)
    text = re.sub(r"[‘'](?=(?:tis|twas|twill|twere|em|neath|mong|gainst|till|\d\ds?)\b)", "’", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<=\w) '(?=(?:s|d|t|m|ll|re|ve)\b)", "’", text)  # Dickinson's "there 's"
    text = re.sub(r"(^|[\s(“\"]|—(?='\w))'", r"\1‘", text, flags=re.MULTILINE).replace("'", "’")
    text = re.sub(r'(^|[\s(‘]|—(?="[\w‘’]))"', r"\1“", text, flags=re.MULTILINE).replace('"', "”")
    return re.sub(r"(?<=\S) {2,}", " ", text)


def _fix(text: str, pick: dict) -> str:
    """Slips in the source, put right by hand: `[wrong, right]`, or `[wrong,
    right, times]` when it happens more than once. Any run of spaces or line
    breaks matches any other."""
    for wrong, right, *times in pick.get("fixes", []):
        text, n = re.subn(r"\s+".join(map(re.escape, wrong.split())), lambda _, r=right: r, text)
        if n != (times[0] if times else 1):
            sys.exit(f"FAIL: {pick['slug']}: fix applies {n} times: {wrong!r}")
    return text


def _indent(line: str, margin: int) -> str:
    """The class for a line's indent. One space is only a hung quote mark."""
    level = min((len(line) - len(line.lstrip()) - margin) // 2, 12)
    return f' class="i{level}"' if level > 0 else ""


def _prose(pick: dict, lines: list[str]) -> tuple[str, str, int]:
    """Paragraphs are split by blank lines. A block with every line indented is
    verse, so it keeps its lines, unless the pick says `"indented": "letters"`:
    then it's a letter, and runs on into the next one until there is a signature.
    `drop_note_marks` takes out a
    book's own footnote numbers, such as [1] or (1)."""
    page = "\n".join(lines)
    if pick.get("drop_note_marks"):
        page = re.sub(r" ?\[\d+\]| ?\(\d+\)", "", page)
    page = _fix(page, pick)
    out, words, pictures = [], [], 0
    if heading := pick.get("lead_heading"):  # a numeral too short to find a `first` line by
        out.append(f"<h3>{heading}</h3>")
    for block in re.split(r"\n\s*\n", page):
        rows = [ln for ln in block.split("\n") if ln.strip()]
        joined = " ".join(ln.strip() for ln in rows)
        if not rows:
            continue
        if re.fullmatch(r"\[(Illustration|Picture).*\][A-Z .,’'-]*|Illustration: .*", joined):
            pictures += 1
            continue
        if re.fullmatch(r"[*\s.·-]+", joined):
            out.append("<hr />")
            continue
        if re.search(r"\[(Illustration|Picture|Footnote|\d+\])", joined):
            sys.exit(f"FAIL: {pick['slug']}: a note or picture is mixed into the text: {joined[:80]!r}")
        if joined.count("_") % 2:
            sys.exit(f"FAIL: {pick['slug']}: an italic mark has no partner: {joined[:80]!r}")
        if pick.get("indented") == "letters" and any(ln.startswith("  ") for ln in rows):
            # Telegrams and cuttings: the far-indented lines are where it's from
            # and who signed it, and the rest is one paragraph.
            parts = []
            for far, group in itertools.groupby(rows, key=lambda ln: ln.startswith(" " * 16)):
                group = [ln.strip() for ln in group]
                parts += [(i > 0 and far, html.escape(typeset(t), quote=False)) for i, t in enumerate(group if far else [" ".join(group)], len(parts))]
            words += [t for _, t in parts]
            body = "".join(f'<p class="signature">{t}</p>' if sign else f"<p>{t}</p>" for sign, t in parts) + "</blockquote>"
            if out and out[-1].startswith('<blockquote class="letter">') and 'class="signature"' not in out[-1]:
                out[-1] = out[-1].removesuffix("</blockquote>") + body  # the same letter's next paragraph
            else:
                out.append('<blockquote class="letter">' + body)
            continue
        # Lines stay apart in verse, and where each is a whole italic phrase.
        indented = all(ln.startswith("  ") for ln in rows)
        lined = len(rows) > 1 and (indented or all(re.fullmatch(r"_[^_]+_", ln.strip()) for ln in rows))
        text = html.escape(typeset("\n".join(ln.strip() for ln in rows) if lined else joined), quote=False)
        text = re.sub(r"_([^_]+)_", r"<i>\1</i>", text)
        words.append(re.sub(r"<[^>]+>", "", text))
        if lined and indented:
            margin = min(len(ln) - len(ln.lstrip()) for ln in rows)
            marked = [f"<span{_indent(ln, margin)}>{t}</span>" for ln, t in zip(rows, text.split("\n"), strict=True)]
            out.append('<blockquote class="verse"><p>' + "<br />".join(marked) + "</p></blockquote>")
        elif re.fullmatch(r"[IVX]+\.?", joined):
            out.append(f"<h3>{text}</h3>")
        elif indented and rows[0].startswith(" " * 16):
            out.append(f'<p class="centred">{text}</p>')
        else:
            out.append("<p>" + text.replace("\n", "<br />") + "</p>")
    return "<div>" + "".join(out) + "</div>", " ".join(" ".join(words).split()), pictures


def from_gutenberg(pick: dict, cache: Path) -> tuple[str, str, int]:
    lines = fetch(PG_TXT.format(id=pick["gutenberg_id"]), cache).split("\n")
    bare = [re.sub(r"\s{3,}\d+$", "", ln).strip().strip("_") for ln in lines]
    starts = [i for i, ln in enumerate(bare) if ln == pick["first"].strip("_")]
    # A first line can also sit in the contents page, and a last line can be a
    # refrain, so `first_n` / `last_n` say which one is meant.
    if len(starts) < pick.get("first_n", 1):
        sys.exit(f"FAIL: {pick['slug']}: first line not found in #{pick['gutenberg_id']}")
    start = starts[pick.get("first_n", 1) - 1]
    reach = 400 if pick["kind"] == "poem" else 3000  # lines
    ends = [i for i in range(start, min(start + reach, len(bare))) if bare[i] == pick["last"].strip("_")]
    n = pick.get("last_n", 1)
    if len(ends) < n:
        sys.exit(f"FAIL: {pick['slug']}: last line not found in #{pick['gutenberg_id']}")
    if pick["kind"] == "story":
        return _prose(pick, lines[start : ends[n - 1] + 1])
    # `bare` is for matching; the kept lines still have their _italic_ marks.
    kept = [re.sub(r"\s{3,}\d+$", "", ln).strip() for ln in lines]
    body = [(re.match(r"\s*", lines[i]).end(), kept[i]) for i in range(start, ends[n - 1] + 1)]
    # A picture between two lines isn't a stanza break: drop it and its blanks.
    for i in [i for i, (_, ln) in enumerate(body) if re.fullmatch(r"\[.*\]", ln)]:
        body[i] = (0, None)
        for step in (-1, 1):
            j = i + step
            while body[j][1] in ("", None):
                body[j] = (0, None)
                j += step
    body = [(pad, ln) for pad, ln in body if ln is not None]
    margin = min(pad for pad, ln in body if ln)
    text = "\n".join(" " * (pad - margin) + ln if ln else "" for pad, ln in body)
    text = re.sub(r"\n{3,}", "\n\n", typeset(text))
    text = _fix(text, pick)
    if text.count("_") % 2:
        sys.exit(f"FAIL: {pick['slug']}: an italic mark has no partner")
    if not re.search(r"[^\W_]", re.sub(r"_[^_]*_", "", text)):
        text = text.replace("_", "")  # a whole poem in italics is only how that book printed it
    stanzas, italic = [], False
    for stanza in text.split("\n\n"):
        spans = []
        for ln in stanza.split("\n"):
            runs = []  # italics can run over several lines, so each line opens and closes its own
            for i, run_ in enumerate(ln.strip().split("_")):
                italic ^= i > 0
                safe = html.escape(run_, quote=False)
                runs.append(f"<i>{safe}</i>" if italic and safe else safe)
            spans.append(f"<span{_indent(ln, 0)}>{''.join(runs)}</span>")
        stanzas.append("<p>" + "<br />".join(spans) + "</p>")
    return '<div class="poem">' + "".join(stanzas) + "</div>", re.sub(r"^ (?=\S)", "", text.replace("_", ""), flags=re.MULTILINE), 0


# --- Wikisource --------------------------------------------------------------


def from_wikisource(pick: dict, cache: Path) -> tuple[str, str, int]:
    """Prose from a proofread scan, at the page revision in `revision`. (That pins
    the page, not the scan pages it pulls in.) The title block is in centred `<div>`s, so
    the story is the top-level `<p>`s. A `<br/>` that opens one is a scene break."""
    page = json.loads(fetch(WIKISOURCE.format(pick["revision"]), cache))["parse"]["text"]
    if unchecked := set(re.findall(r'data-page-quality="(\d)"', page)) - {"4"}:
        sys.exit(f"FAIL: {pick['slug']}: scan pages not proofread twice: {unchecked}")
    root = ET.fromstring(re.sub(r"<style.*?</style>|<!--.*?-->", "", page, flags=re.DOTALL))
    scan = root.find("div[@class='prp-pages-output']")
    if scan is None and "compared_with" not in pick:
        sys.exit(f"FAIL: {pick['slug']}: no scan behind the page, so it needs `compared_with`")
    out = []
    for p in (root if scan is None else scan).findall("p"):
        if p.find("br") is not None and not (p.text or "").strip():
            out.append("<hr />")
        said = "".join(f"<i>{html.escape(''.join(e.itertext()), quote=False)}</i>" if e.tag == "i" else html.escape(t, quote=False) for e, t in _runs(p))
        said = re.sub(r"—+", "—", " ".join(said.replace("\u200b", "").split()))
        if scan is None:
            said = typeset(said)  # typed in by hand, with straight quotes
        out.append("<p>" + re.sub(r"\. \. \.( \.)?", lambda m: "…." if m[1] else "…", said) + "</p>")
    markup = _fix("".join(out), pick)
    return f"<div>{markup}</div>", html.unescape(re.sub(r"<[^>]+>", "", markup.replace("</p>", " "))), 0


def _runs(e: ET.Element) -> Iterator[tuple[ET.Element, str]]:
    """Each stretch of text with the element it sits in, `<i>`s whole."""
    if e.tag == "i":
        yield e, ""
        return
    yield e, e.text or ""
    for child in e:
        yield from _runs(child)
        yield e, child.tail or ""


# --- our own translations ----------------------------------------------------


def from_translation(pick: dict, _cache: Path) -> tuple[str, str, int]:
    """Markdown we wrote: paragraphs, *italics*, `### 2` section numbers, `> ` for
    signs and telegrams, and `[^1]` notes, nothing else.
    Notes go at the end, linked both ways, with ids that are unique in a book."""
    _, paragraphs, notes = translations.read(SOURCES_DIR / "story" / pick["translation"])
    slug = pick["slug"]

    def inline(text: str) -> str:
        text = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", html.escape(text, quote=False))
        if "*" in text:
            sys.exit(f"FAIL: {slug}: stray * in {text[:60]!r}")
        link = rf'<sup><a class="noteref" id="{slug}-ref-\1" href="#{slug}-note-\1">\1</a></sup>'
        return re.sub(r"\[\^(\w+)\]", link, text)

    def block(p: str) -> str:
        if p.startswith("### "):
            return f"<h3>{inline(p[4:])}</h3>"
        if p.startswith("> "):
            lines = [inline(ln.removeprefix(">").strip()) for ln in p.split("\n")]
            return f'<blockquote><p class="inscription">{"<br />".join(lines)}</p></blockquote>'
        return f"<p>{inline(p)}</p>"

    body = "".join(map(block, paragraphs))
    if notes:
        items = (f'<p id="{slug}-note-{n}"><a href="#{slug}-ref-{n}">{n}</a>. {inline(t)}</p>' for n, t in notes.items())
        body += '<section class="notes">' + "".join(items) + "</section>"
    words = re.sub(r"\[\^\w+\]|\*|^(###|>) ", "", "\n".join(paragraphs), flags=re.MULTILINE)
    return f"<div>{body}</div>", words, 0


READERS = {"translation": from_translation, "gutenberg_id": from_gutenberg, "wikisource": from_wikisource}


# --- run ---------------------------------------------------------------------


# The facts about a piece that go from `picks.json` into `texts.json`. The rest is for fetching it or for the build.
COPIED = ["slug", "title", "author", "died", "translator", "translator_died", "published", "series", "excerpt_of"]


def run(pick: dict, out: Path, cache: Path) -> dict:
    get = next((f for key, f in READERS.items() if key in pick), from_standard_ebooks)
    markup, text, pictures = get(pick, cache)
    (out / pick["kind"] / "text" / f"{pick['slug']}.xhtml").write_text(markup + "\n", encoding="utf-8")
    row = {k: pick[k] for k in COPIED if k in pick}
    if "gutenberg_id" in pick:
        row |= {"source": "gutenberg", "source_url": f"https://www.gutenberg.org/ebooks/{pick['gutenberg_id']}"}
    elif "wikisource" in pick:
        row |= {"source": "wikisource", "source_url": "https://en.wikisource.org/wiki/" + quote(pick["wikisource"].replace(" ", "_"))}
    elif "translation" in pick:
        meta, *_ = translations.read(SOURCES_DIR / "story" / pick["translation"])
        original, *_ = translations.read((SOURCES_DIR / "story" / pick["translation"]).parent / meta["translated_from"])
        row |= {"source": "curios", "source_url": original["source"], "translated_from": original["lang"]}
        row["title_original"] = re.sub(r" \(.*\)$", "", original["title_en"])  # in Roman letters, for a byline
    else:
        row |= {"source": "standard-ebooks", "source_url": SE_PAGE + pick["repo"].replace("_", "/")}
    row |= {"lang": "en", "free_in": pick["free_in"] if "translation" in pick else pick.get("free_in", "US"), "path": f"{pick['kind']}/{pick['slug']}.xhtml"}
    row |= {"words": len(text.split())}
    if pictures:
        row["pictures_removed"] = pictures
    if pick["kind"] == "poem":
        row |= {"lines": sum(1 for ln in text.split("\n") if re.search(r"\w", ln) and not re.fullmatch("[IVX]+", ln.strip())), "text": text}
    return row


def main() -> None:
    ap = argparse.ArgumentParser(description="Fetch picked short stories and poems")
    ap.add_argument("--out", type=Path, default=SOURCES_DIR)
    ap.add_argument("--only", choices=KINDS)
    args = ap.parse_args()
    cache = CACHE

    for kind in [args.only] if args.only else KINDS:
        picks = json.loads((SOURCES_DIR / kind / "picks.json").read_text(encoding="utf-8"))
        slugs = [p["slug"] for p in picks]
        if len(set(slugs)) != len(slugs):
            sys.exit(f"FAIL: duplicate slug in {kind}/picks.json")
        folder = args.out / kind / "text"
        folder.mkdir(parents=True, exist_ok=True)
        # Prime the cache one book at a time per URL, so threads never race on a file.
        with ThreadPoolExecutor(8) as pool:
            urls = {PG_TXT.format(id=p["gutenberg_id"]) if "gutenberg_id" in p else SE_RAW.format(**p) for p in picks if "gutenberg_id" in p or "repo" in p}
            list(pool.map(lambda u: fetch(u, cache), sorted(urls)))
        rows = [run(p | {"kind": kind}, args.out, cache) for p in picks]
        write_json(args.out / kind / "texts.json", rows)
        for old in sorted({f.stem for f in folder.glob("*.xhtml")} - set(slugs)):
            (folder / f"{old}.xhtml").unlink()
            print(f"{kind}: removed {old}, no longer picked")
        print(f"{kind}: {len(rows)} fetched, {sum(r['words'] for r in rows):,} words")


if __name__ == "__main__":
    main()
