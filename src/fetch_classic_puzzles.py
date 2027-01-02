"""Fetch the old puzzle-book puzzles picked in `sources/classic-puzzle/picks.json`,
with their pictures.

Out-of-band helper, not part of the build. The words come from Project
Gutenberg's HTML of the book. Its pictures are only 300 to 600 pixels wide, so
ours are cut from the Internet Archive's scan of the same printed page: `page`
is the page and `box` is where on it, as fractions (left, top, right, bottom).

Writes, under `sources/classic-puzzle/`:
  text/<slug>.xhtml, text/<slug>-answer.xhtml   fragments for an EPUB chapter
  text/images/<slug>-1.png ...                  what those fragments show
  texts.json                                    word counts and picture sizes

`--place` finds `page` and `box` for any picture in `picks.json` that has no box
yet, by matching Gutenberg's copy of it against the scanned page.

Nothing is dropped quietly. Every picture Gutenberg has in a puzzle must be in
the pick's `images` or, if it strayed in from the puzzle next door, `not_ours`.

Usage:
    uv run --group scrape python src/fetch_classic_puzzles.py --place   # new picks: fill in page and box
    uv run --group scrape python src/fetch_classic_puzzles.py
    uv run --group scrape python src/fetch_classic_puzzles.py --out /tmp/puzzles   # look before you overwrite
"""

import argparse
import html
import io
import re
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image, ImageFilter

from classic_puzzles import KIND, fetch_hash, load
from common import ROOT, SOURCES_DIR, write_json
from fetch_texts import download, fetch, typeset

PG_IMAGE = "https://www.gutenberg.org/cache/epub/{id}/images/{name}"
PG_HTML = "https://www.gutenberg.org/cache/epub/{id}/pg{id}-images.html"
SCAN = "https://archive.org/download/{scan}/page/{page}.jpg"
KEPT = {"sup": ("\ue000", "\ue001"), "sub": ("\ue002", "\ue003"), "br": ("\ue004", "")}  # stand-ins while the quotes are set
TWO_WORDS = {"there|is"}  # a page number with no space round it nearly always sits inside one word
WIDEST, TALLEST = 1264, 1500  # a 7-inch Kindle's screen, less room for a line of text


def cut(pick: dict, soup: BeautifulSoup) -> tuple[list[Tag], list[Tag]]:
    """The question's and the answer's blocks. Both books head each with its
    number, and link the two headings to each other."""
    heads = [h for h in soup.find_all(["h2", "p"]) if re.match(rf"\s*{pick['number']}\s*\.\s*—", h.get_text()) and h.find("a", id=True)]
    if len(heads) != 2:
        sys.exit(f"FAIL: {pick['slug']}: {len(heads)} headings numbered {pick['number']}, not a question and an answer")
    parts = []
    for head in heads:
        if pick["title"].lower() not in typeset(head.get_text()).lower():
            sys.exit(f"FAIL: {pick['slug']}: number {pick['number']} is {head.get_text()!r}")
        part = []
        for el in head.find_next_siblings():
            if el.name == "hr" or re.fullmatch(r"h\d", el.name) or el.find("a", id=re.compile(r"^(X_\d|[ps]\d)")):
                break
            part.append(el)
        parts.append(part)
    return parts[0], parts[1]


def words_of(el: Tag, slug: str) -> str:
    """A paragraph as marked-up text, with `_` standing for italics until the
    quotes are set."""
    out = ""
    for node in el.children:
        if isinstance(node, NavigableString):
            out += str(node)
        elif node.name == "i":
            out += f"_{node.get_text()}_"
        elif node.name == "a" or (node.name == "span" and set(node.attrs) == {"style"}):  # a span that only indents
            out += words_of(node, slug)
        elif node.name in KEPT:
            start, end = KEPT[node.name]
            out += start + words_of(node, slug) + end
        elif node.name != "span" or "pagenum" not in node.get("class", []):
            sys.exit(f"FAIL: {slug}: <{node.name}> in a paragraph: {node.get_text()[:60]!r}")
        elif (out.split() or [""])[-1] + "|" + (str(node.next_sibling).split() or [""])[0] in TWO_WORDS:
            out += " "
    return out


def fragment(pick: dict, part: list[Tag], images: list[dict]) -> tuple[str, int]:
    out, words = [], 0
    for el in part:
        for img in el.find_all("img"):
            name = img["src"].rsplit("/", 1)[-1]
            if name in pick.get("not_ours", []):
                continue
            if not (ours := [i for i in images if i["gutenberg"] == name]):
                sys.exit(f"FAIL: {pick['slug']}: picture {name} is not in the pick's images or not_ours")
            out += [f'<figure><img src="images/{i["file"]}" alt="{html.escape(i["alt"])}" /></figure>' for i in ours]
        if el.name == "p" and (text := " ".join(words_of(el, pick["slug"]).split()).removesuffix(KEPT["br"][0]).strip()):
            words += len(text.split())
            text = html.escape(typeset(text), quote=False).replace("(sqrt{63})", "√63")
            text = re.sub(r"_([^_]+)_", r"<i>\1</i>", text)
            # Gutenberg types a printed 27³⁄₁₁ as 27-3/11.
            text = re.sub(r"(\d+)-(\d+)/(\d+)", r"\1<sup>\2</sup>⁄<sub>\3</sub>", text)
            # A paragraph that a page break and a picture cut in two: mend it, below the picture.
            cut_off = next((i for i in range(len(out) - 1, -1, -1) if out[i].startswith("<p>")), None)
            if cut_off is not None and text[0].islower() and re.search(r"[a-z,]</p>$", out[cut_off]):
                text = out.pop(cut_off)[3:-4] + " " + text
                print(f"look: {pick['slug']}: joined a paragraph that a picture split: {text[:60]}...")
            for tag, (start, end) in KEPT.items():
                text = text.replace(start, f"<{tag}>").replace(end, f"</{tag}>") if end else re.sub(f" ?{start} ?", f"<{tag} />", text)
            text = text.replace("</sup>/<sub>", "</sup>⁄<sub>")
            out.append(f"<p>{text}</p>")
        elif el.name != "p" and (text := el.get_text(" ", strip=True)):
            sys.exit(f"FAIL: {pick['slug']}: <{el.name}> with words in it, which needs its own markup: {text[:60]!r}")
    return "<div>" + "".join(out) + "</div>\n", words


def without_specks(im: Image.Image, smallest: int) -> Image.Image:
    """Paper dust out of a plain diagram: any mark of fewer than `smallest`
    pixels that touches nothing else. Not for drawings, which have real dots."""
    shade = np.array(im)
    left = set(zip(*np.nonzero(shade < 250), strict=True))
    while left:
        mark = [left.pop()]
        for y, x in mark:  # grows as it goes
            near = {(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)} & left
            left -= near
            mark += near
        if len(mark) < smallest:
            shade[tuple(zip(*mark, strict=True))] = 255
    return Image.fromarray(shade)


def picture(image: dict, page: Path) -> Image.Image:
    """One picture cut from a scanned page: paper white, ink black, edges grey.
    `ink` is how dark a mark must be, as a share of the paper, to be printing.
    Lower it where a reader has pencilled on the page."""
    full = Image.open(page).convert("L")
    left, top, right, bottom = image["box"]
    crop = full.crop((round(left * full.width), round(top * full.height), round(right * full.width), round(bottom * full.height)))
    small = crop.resize((crop.width // 8, crop.height // 8))
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6)).resize(crop.size)
    shade = np.asarray(crop, float) / np.maximum(np.asarray(paper, float), 1)
    ink = image.get("ink", 0.8)
    clean = Image.fromarray((np.clip((shade - ink + 0.35) / 0.35, 0, 1) * 255).astype("uint8"))
    if "specks" in image:
        clean = without_specks(clean, image["specks"])
    # Trim to the drawing. The median filter keeps dust from counting as part of it.
    box = clean.filter(ImageFilter.MedianFilter(5)).point(lambda v: 255 * (v < 128)).getbbox()
    clean = clean.crop((max(box[0] - 12, 0), max(box[1] - 12, 0), min(box[2] + 12, clean.width), min(box[3] + 12, clean.height)))
    for left, top, right, bottom in image.get("wipe", []):  # a blot too big for `specks`, as fractions of the finished picture
        clean.paste(255, (round(left * clean.width), round(top * clean.height), round(right * clean.width), round(bottom * clean.height)))
    scale = min(WIDEST / clean.width, TALLEST / clean.height, image.get("enlarge", 1))
    clean = clean.resize((round(clean.width * scale), round(clean.height * scale)), Image.Resampling.LANCZOS)
    return clean.quantize(16, dither=Image.Dither.NONE)


def ink_map(im: Image.Image, width: int) -> np.ndarray:
    small = im.resize((width, round(im.height * width / im.width)), Image.Resampling.LANCZOS)
    return 255 - np.asarray(small.filter(ImageFilter.GaussianBlur(1)), float)


def best_match(page: np.ndarray, drawing: Image.Image, widths: range) -> tuple[float, int, int, int, int]:
    """How good the best match is (1 is perfect), and its left, top, right and
    bottom: normalised cross-correlation over the page, at each width."""

    def windows(values: np.ndarray, h: int, w: int) -> np.ndarray:
        total = np.pad(values, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        return total[h:, w:] - total[:-h, w:] - total[h:, :-w] + total[:-h, :-w]

    best = (-1.0, 0, 0, 0, 0)
    for width in widths:
        mark = ink_map(drawing, width)
        h, w = mark.shape
        if h > page.shape[0] or w > page.shape[1]:
            break
        mark -= mark.mean()
        size = (page.shape[0] + h, page.shape[1] + w)
        match = np.fft.irfft2(np.fft.rfft2(page, size) * np.conj(np.fft.rfft2(mark, size)), size)[: page.shape[0] - h + 1, : page.shape[1] - w + 1]
        spread = windows(page**2, h, w) - windows(page, h, w) ** 2 / (h * w)
        match /= np.sqrt(np.maximum(spread, 1) * (mark**2).sum())
        y, x = (int(v) for v in np.unravel_index(match.argmax(), match.shape))
        best = max(best, (float(match[y, x]), x, y, x + w, y + h))
    return best


def find_box(job: tuple[Path, Path]) -> tuple[float, list[float]]:
    """Where a picture is on a page, and how good the match is. Looks at the
    whole page small, then closer round the best place."""
    scan = Image.open(job[0]).convert("L")
    drawing = Image.open(io.BytesIO(job[1].read_bytes())).convert("RGBA")
    drawing = Image.alpha_composite(Image.new("RGBA", drawing.size, "white"), drawing).convert("L")
    score, *rough = best_match(ink_map(scan, 320), drawing, range(40, 321, 4))
    page = ink_map(scan, 960)
    left, top = max(3 * rough[0] - 20, 0), max(3 * rough[1] - 20, 0)
    near = page[top : 3 * rough[3] + 20, left : 3 * rough[2] + 20]
    wide = 3 * (rough[2] - rough[0])
    score, *fine = best_match(near, drawing, range(wide - 14, wide + 15, 2))
    edges = ((left + fine[0]) / 960, (top + fine[1]) / page.shape[0], (left + fine[2]) / 960, (top + fine[3]) / page.shape[0])
    return score, [round(e, 4) for e in edges]


def place(picks: dict, soups: dict, cache: Path) -> None:
    todo = [(p, i) for p in picks["puzzles"] for i in p["images"] if "box" not in i]
    jobs = []
    for pick, image in todo:
        book = picks["books"][pick["book"]]
        if "page" not in image:
            img = soups[pick["book"]].find("img", src=re.compile(rf"/{re.escape(image['gutenberg'])}$"))
            image["page"] = int(re.search(r"\d+", img.find_previous("span", class_="pagenum").get_text())[0])
        scan = download(SCAN.format(scan=book["scan"], page=image["page"]), cache)
        jobs.append((scan, download(PG_IMAGE.format(id=book["gutenberg_id"], name=image["gutenberg"]), cache)))
    with ProcessPoolExecutor() as pool:
        for (pick, image), (score, box) in zip(todo, pool.map(find_box, jobs), strict=True):
            image["box"] = box
            print(f"{'ok   ' if score > 0.75 else 'CHECK'} {score:.2f} {pick['slug']} {image['gutenberg']} page {image['page']} {box}")
    write_json(SOURCES_DIR / KIND / "picks.json", picks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=SOURCES_DIR / KIND)
    parser.add_argument("--place", action="store_true", help="only fill in page and box for new pictures")
    args = parser.parse_args()
    cache = ROOT / ".cache" / "reading"  # the same one fetch_texts.py uses
    cache.mkdir(parents=True, exist_ok=True)

    picks = load("picks")
    books = picks["books"]
    soups = {k: BeautifulSoup(fetch(PG_HTML.format(id=b["gutenberg_id"]), cache), "lxml") for k, b in books.items()}
    if args.place:
        place(picks, soups, cache)
        return
    scans = {(p["book"], i["page"]) for p in picks["puzzles"] for i in p["images"]}
    with ThreadPoolExecutor(4) as pool:
        pages = dict(zip(scans, pool.map(lambda s: download(SCAN.format(scan=books[s[0]]["scan"], page=s[1]), cache), scans), strict=True))

    with tempfile.TemporaryDirectory() as tmp:  # so a failure leaves the old files alone
        made = Path(tmp) / "text"
        texts = write_texts(picks, soups, pages, made)
        shutil.rmtree(args.out / "text", ignore_errors=True)
        shutil.copytree(made, args.out / "text")
    write_json(args.out / "texts.json", texts)
    print(f"{KIND}: {len(texts)} fetched, {sum(len(t['images']) for t in texts.values())} pictures")


def write_texts(picks: dict, soups: dict, pages: dict, folder: Path) -> dict:
    (folder / "images").mkdir(parents=True)
    texts = {}
    for pick in picks["puzzles"]:
        slug = pick["slug"]
        question, answer = cut(pick, soups[pick["book"]])
        seen = {i["src"].rsplit("/", 1)[-1] for el in question + answer for i in el.find_all("img")}
        if missing := {i["gutenberg"] for i in pick["images"]} - seen:
            sys.exit(f"FAIL: {slug}: not in this puzzle: {missing}")
        in_question = {i["src"].rsplit("/", 1)[-1] for el in question for i in el.find_all("img")}
        images, count = [], {"question": 0, "answer": 0}
        for image in pick["images"]:
            where = "question" if image["gutenberg"] in in_question else "answer"
            count[where] += 1
            file = f"{slug}{'-answer' if where == 'answer' else ''}-{count[where]}.png"
            made = picture(image, pages[pick["book"], image["page"]])
            made.save(folder / "images" / file, optimize=True)
            images.append({"gutenberg": image["gutenberg"], "file": file, "in": where, "alt": image["alt"], "width": made.width, "height": made.height})
        texts[slug] = {"pick": fetch_hash(pick), "images": [{k: v for k, v in i.items() if k != "gutenberg"} for i in images]}
        for name, part, key in ((slug, question, "words"), (f"{slug}-answer", answer, "answer_words")):
            markup, texts[slug][key] = fragment(pick, part, images)
            (folder / f"{name}.xhtml").write_text(markup, encoding="utf-8")
    return texts


if __name__ == "__main__":
    main()
