"""Fetch the old pages for the survival cards picked in `sources/survival/picks.json`,
and turn our drawings into pictures.

Out-of-band helper, not part of the build. Each pick names a book on Project
Gutenberg and the first and last words of a passage. Everything between them is
kept word for word, except what the pick's `fixes` put right.

Writes, under `sources/survival/`:
  old/<slug>.xhtml               the old page, to go inside a card
  images/<slug>-1.png ...        the book's pictures
  images/<slug>-drawing.png      ours, from drawings/<slug>.svg
  texts.json                     picture sizes, and what each was made from

Every picture inside a passage must be in the pick's `images`. One that is in
`images` but not in the passage goes before the first paragraph. `paper` turns
that grey, and anything lighter, white: for a scan with the next page showing
through.

Usage:
    uv run --group scrape python src/fetch_survival.py
"""

import html
import io
import re
import shutil
import sys

import resvg_py
from PIL import Image

from common import write_json
from fetch_classic_puzzles import PG_HTML, PG_IMAGE
from fetch_texts import _fix, download, fetch, typeset
from survival import SOURCE, fetch_hash, load

WIDTH = 1264  # a 7-inch Kindle's screen
PAGE_NUMBER = r'<span[^>]*class="(?:pagenum|pageno|pb|page)[^>]*>.*?</span>|\{\d+\}'


def passage(pick: dict, page: str) -> str:
    """The passage as plain text: `_` round italics, ¶ between blocks, [[name]] for a picture."""
    page = re.sub(PAGE_NUMBER, "", page, flags=re.DOTALL)
    page = re.sub(r'<img[^>]*src="(?:[^"]*/)?([^"/]+)"[^>]*>', r" ¶ [[\1]] ¶ ", page)
    page = re.sub(r"</p>|<br ?/?>|</h\d>", " ¶ ", page)
    page = re.sub(r"</?(?:i|em)\b[^>]*>", "_", page)
    text = re.sub(r"[“”]", '"', re.sub(r"[‘’]", "'", html.unescape(re.sub(r"<[^>]+>", "", page))))
    text = " ".join(text.split())

    def find(words: str, after: int = 0) -> re.Match:
        """Spaces, italics and breaks may fall anywhere between the words."""
        pattern = r"[ _¶]*".join("_*".join(map(re.escape, w)) for w in words.split())
        found = list(re.compile(pattern).finditer(text, after))
        if not found or (not after and len(found) > 1):
            sys.exit(f"FAIL: {pick['slug']}: {words!r} is in the book {len(found)} times")
        return found[0]

    start = find(pick["start"]).start()
    text = text[start : find(pick["end"], start).end()]
    text = re.sub(r"(?<=[\w.,\"]) ¶ (?=[a-z])", " ", text)  # a page break in mid-sentence
    return _fix(text, pick)


def old_page(pick: dict, text: str) -> str:
    def figure(i: dict) -> str:
        caption = f"<figcaption>{html.escape(i['caption'], quote=False)}</figcaption>" if "caption" in i else ""
        return f'<figure><img src="images/{i["file"]}" alt="{html.escape(i["alt"])}" />{caption}</figure>'

    images = {i["gutenberg"]: i for i in pick["images"]}
    inside = re.findall(r"\[\[(.+?)\]\]", text)
    if extra := set(inside) - set(images):
        sys.exit(f"FAIL: {pick['slug']}: pictures not in the pick: {sorted(extra)}")
    out = [figure(i) for name, i in images.items() if name not in inside]
    for block in (b.strip() for b in text.split("¶")):
        if name := re.fullmatch(r"\[\[(.+)\]\]", block):
            out.append(figure(images[name[1]]))
        elif block.strip("_ ") and block.strip("_ ") not in pick.get("captions", []):
            # An underscore with no partner is italics that run on past this block.
            block = block if block.count("_") % 2 == 0 else block.replace("_", "")
            out.append(f"<p>{re.sub(r'_([^_]+)_', r'<i>\1</i>', html.escape(typeset(block), quote=False))}</p>")
    return "\n".join(out) + "\n"


def save(im: Image.Image, name: str) -> dict:
    im.save(SOURCE / "images" / name, optimize=True)
    return {"file": name, "width": im.width, "height": im.height}


def main() -> None:
    picks, texts = load("picks"), {}
    for folder in ("old", "images"):
        shutil.rmtree(SOURCE / folder, ignore_errors=True)
        (SOURCE / folder).mkdir()
    for pick in picks["cards"]:
        slug, made, number = pick["slug"], fetch_hash(pick), picks["books"][pick["book"]]["gutenberg_id"]
        pictures = []
        for n, image in enumerate(pick["images"], 1):
            im = Image.open(download(PG_IMAGE.format(id=number, name=image["gutenberg"]))).convert("L")
            if paper := image.get("paper"):
                im = im.point([min(255, v * 255 // paper) for v in range(256)])
            image["file"] = f"{slug}-{n}.png"
            pictures.append(save(im, image["file"]) | {"alt": image["alt"], "by": "book"})
        if (drawing := SOURCE / "drawings" / f"{slug}.svg").exists():
            im = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=drawing.read_text(encoding="utf-8"), width=WIDTH)))).convert("L")
            ours = (SOURCE / "cards" / f"{slug}.xhtml").read_text(encoding="utf-8")
            if not (alt := re.search(rf'<img src="images/{slug}-drawing\.png" alt="([^"]+)"', ours)):
                sys.exit(f"FAIL: {slug}: cards/{slug}.xhtml doesn't show its drawing")
            pictures.append(save(im, f"{slug}-drawing.png") | {"alt": html.unescape(alt[1]), "by": "curios"})
        text = passage(pick, fetch(PG_HTML.format(id=number)))
        (SOURCE / "old" / f"{slug}.xhtml").write_text(old_page(pick, text), encoding="utf-8")
        texts[slug] = {"pick": made, "images": pictures}
        print(f"  {slug}: {len(text.split())} old words, {len(pictures)} pictures")
    write_json(SOURCE / "texts.json", texts)


if __name__ == "__main__":
    main()
