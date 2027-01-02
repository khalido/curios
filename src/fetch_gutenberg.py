"""Fetch public-domain book texts listed in `sources/book/sources.json` from Project Gutenberg.

Out-of-band helper for reproducing or expanding the `book` quote dataset.
Not part of the build core.

Usage:
    uv run python src/fetch_gutenberg.py --out /tmp/gutenberg_books
"""

import argparse
import json
import shutil
from pathlib import Path

from common import SOURCES_DIR
from fetch_texts import PG_TXT, download

REGISTRY = SOURCES_DIR / "book" / "sources.json"


def fetch_book(gutenberg_id: int, out_dir: Path) -> Path:
    return shutil.copy(download(PG_TXT.format(id=gutenberg_id)), out_dir / f"pg{gutenberg_id}.txt")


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
