"""Fetch public-domain book texts listed in `sources/book/sources.json` from Project Gutenberg.

Out-of-band helper for reproducing or expanding the `book` quote dataset.
Not part of the build core.

Usage:
    uv run python src/fetch_gutenberg.py --out /tmp/gutenberg_books
"""

import argparse
import json
import urllib.request
from pathlib import Path

from common import SOURCES_DIR

REGISTRY = SOURCES_DIR / "book" / "sources.json"
UA = "curios/1.0 (+https://github.com/khalido/curios)"


def fetch_book(gutenberg_id: int, out_dir: Path) -> Path:
    url = f"https://www.gutenberg.org/cache/epub/{gutenberg_id}/pg{gutenberg_id}.txt"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    dest = out_dir / f"pg{gutenberg_id}.txt"
    with urllib.request.urlopen(req, timeout=30) as resp:
        dest.write_bytes(resp.read())
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Project Gutenberg book texts")
    parser.add_argument("--out", type=Path, required=True, help="Directory to write pg<id>.txt files")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for book in reg.get("books", []):
        bid = book["gutenberg_id"]
        dest = fetch_book(bid, args.out)
        print(f"  ok #{bid:>5} ({dest.stat().st_size:,} bytes) {book['title']}")


if __name__ == "__main__":
    main()
