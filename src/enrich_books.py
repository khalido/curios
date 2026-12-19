"""Enrich the clock quote dataset with Open Library + Wikipedia metadata.

Idempotent: walks `dist/clock-quotes.json` for unique (title, author) pairs,
looks each up against Open Library (honoring `sources/clock/books_overrides.json`
for titles OL search misses), and writes `dist/books.json` keyed by quote title,
sorted deterministically. Preserves distilled `blurb`, `tidbit`, and
`wikipedia_url` fields across reruns.

Usage:
    uv run python src/enrich_books.py                     # fetch missing OL records
    uv run python src/enrich_books.py --overrides         # apply books_overrides.json
    uv run python src/enrich_books.py --wiki-top 300      # add Wikipedia URLs for top N books
    uv run python src/enrich_books.py --wiki-top 300 --extracts /tmp/books_extracts.jsonl
    uv run python src/enrich_books.py --recheck --limit 20
"""

import argparse
import json
import re
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

from common import DIST_DIR, SOURCES_DIR, normalize_for_key, write_json

CLOCK_QUOTES = DIST_DIR / "clock-quotes.json"
BOOKS_JSON = DIST_DIR / "books.json"
MISSES_TXT = DIST_DIR / "books_misses.txt"
OVERRIDES_JSON = SOURCES_DIR / "clock" / "books_overrides.json"

OL_BASE = "https://openlibrary.org"
COVER_BASE = "https://covers.openlibrary.org/b/id"
WIKI_API = "https://en.wikipedia.org/w/api.php"

# Politeness — OL and Wikipedia ask for a real UA.
USER_AGENT = "curios-enrich/0.1 (https://github.com/khalido/curios)"

SEARCH_FIELDS = (
    "key,title,author_name,cover_i,first_publish_year,edition_count,first_sentence"
)
TIMEOUT = httpx.Timeout(connect=5.0, read=20.0, write=5.0, pool=5.0)
MAX_WORKERS = 6

CONFIDENCE_BAR = 0.5

_STUDY_GUIDE_RE = re.compile(
    r"\b(coles\s*notes|cliffs\s*notes|cliffsnotes|sparknotes|"
    r"spark\s*notes|study\s+guide|reader'?s?\s+guide|"
    r"condensed|abridged|annotated\s+by)\b",
    re.IGNORECASE,
)

_BOOK_HINT_RE = re.compile(
    r"\b(novel|novella|book|short stor|collection|memoir|autobiography|"
    r"play|poem|poetry|anthology|trilogy|series|published|written by|"
    r"author|fiction|non-fiction|fantasy|science fiction|thriller|mystery)\b",
    re.IGNORECASE,
)

PRESERVED_FIELDS = ("blurb", "tidbit", "wikipedia_url")


def _ascii_fold(s: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch)
    ).lower()


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"\w+", _ascii_fold(s)))


def _author_matches(our_author: str, ol_names: list[str]) -> bool:
    our_tokens = {t for t in _tokens(our_author) if len(t) >= 3}
    if not our_tokens or not ol_names:
        return False
    blob = " ".join(ol_names).lower()
    return any(t in blob for t in our_tokens)


def _title_score(our_title: str, ol_title: str) -> float:
    a, b = _tokens(our_title), _tokens(ol_title)
    if not a or not b:
        return 0.0
    return len(a & b) / max(len(a), len(b))


def pick_best(our_title, our_author, candidates):
    best, best_score = None, 0.0
    for c in candidates:
        cand_title = c.get("title", "")
        if _STUDY_GUIDE_RE.search(cand_title):
            continue
        if not _author_matches(our_author, c.get("author_name", [])):
            continue
        score = _title_score(our_title, cand_title)
        score += min(c.get("edition_count", 0), 50) / 5000
        if score > best_score:
            best, best_score = c, score
    if best is None or best_score < CONFIDENCE_BAR:
        return None
    return best, round(min(best_score, 1.0), 3)


def _description_text(work: dict) -> str | None:
    desc = work.get("description")
    if isinstance(desc, dict):
        return desc.get("value")
    return desc


def _merge_preserved(new_rec: dict, existing: dict | None) -> dict:
    if not existing:
        return new_rec
    for k in PRESERVED_FIELDS:
        if existing.get(k) and not new_rec.get(k):
            new_rec[k] = existing[k]
    return new_rec


def enrich_from_olid(
    client: httpx.Client, our_title: str, our_author: str, olid: str
) -> dict:
    """Fetch a work directly by explicit Open Library work ID (override)."""
    r = _get_with_retry(client, f"{OL_BASE}/works/{olid}.json")
    work = r.json()
    covers = [c for c in (work.get("covers") or []) if isinstance(c, int) and c > 0]
    cover_id = covers[0] if covers else None
    cover_url = f"{COVER_BASE}/{cover_id}-L.jpg" if cover_id else None
    first_year = None
    fpd = work.get("first_publish_date") or ""
    m = re.search(r"\b(1\d{3}|20\d{2})\b", str(fpd))
    if m:
        first_year = int(m.group(1))
    return {
        "openlibrary_id": olid,
        "openlibrary_url": f"{OL_BASE}/works/{olid}",
        "cover_id": cover_id,
        "cover_url": cover_url,
        "title": work.get("title") or our_title,
        "author": our_author,
        "first_publish_year": first_year,
        "first_sentence": (work.get("first_sentence") or {}).get("value")
        if isinstance(work.get("first_sentence"), dict)
        else work.get("first_sentence"),
        "description": _description_text(work),
        "subjects": (work.get("subjects") or [])[:8],
        "lookup": {
            "from_author": our_author,
            "score": 1.0,
            "override": True,
        },
    }


def enrich_one(client: httpx.Client, our_title: str, our_author: str) -> dict | None:
    r = _get_with_retry(
        client,
        f"{OL_BASE}/search.json",
        params={"title": our_title, "author": our_author, "limit": 10, "fields": SEARCH_FIELDS},
    )
    candidates = r.json().get("docs", [])

    pick = pick_best(our_title, our_author, candidates)
    if pick is None:
        return None
    cand, score = pick

    work_key = cand["key"]
    olid = work_key.rsplit("/", 1)[-1]

    r = _get_with_retry(client, f"{OL_BASE}{work_key}.json")
    work = r.json()

    cover_id = cand.get("cover_i")
    cover_url = f"{COVER_BASE}/{cover_id}-L.jpg" if cover_id else None

    return {
        "openlibrary_id": olid,
        "openlibrary_url": f"{OL_BASE}/works/{olid}",
        "cover_id": cover_id,
        "cover_url": cover_url,
        "title": cand.get("title"),
        "author": (cand.get("author_name") or [our_author])[0],
        "first_publish_year": cand.get("first_publish_year"),
        "first_sentence": (cand.get("first_sentence") or [None])[0],
        "description": _description_text(work),
        "subjects": (work.get("subjects") or [])[:8],
        "lookup": {
            "from_author": our_author,
            "score": score,
        },
    }


def _is_matching_book_page(data: dict, title: str, author: str) -> bool:
    page_title = re.sub(r"\s*\([^)]*\)$", "", data.get("title") or "")
    if _title_score(title, page_title) < 0.45:
        return False
    blob = f"{data.get('description') or ''} {data.get('extract') or ''}"
    if not _BOOK_HINT_RE.search(blob):
        return False
    author_parts = [p for p in re.findall(r"\w+", _ascii_fold(author)) if len(p) >= 3]
    if author_parts:
        surname = author_parts[-1]
        if surname not in _ascii_fold(blob):
            return False
    return True


def _get_with_retry(client: httpx.Client, url: str, params: dict | None = None, retries: int = 3):
    for attempt in range(retries):
        r = client.get(url, params=params)
        if r.status_code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
            time.sleep(1.5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"failed after {retries} retries: {url}")


def _migrate_book_keys(
    books: dict[str, dict], valid_titles: set[str]
) -> tuple[dict[str, dict], bool]:
    """Migrate orphaned keys after clock.py title normalization, preserving blurbs/tidbits."""
    if not books:
        return books, False
    before_keys = set(books)
    orphans = {normalize_for_key(k): (k, v) for k, v in books.items() if k not in valid_titles}
    for t in valid_titles:
        nk = normalize_for_key(t)
        if nk in orphans:
            old_k, old_v = orphans[nk]
            if t not in books:
                books[t] = old_v
            else:
                books[t] = _merge_preserved(books[t], old_v)
            books.pop(old_k, None)
    cleaned = {k: v for k, v in books.items() if k in valid_titles}
    return cleaned, set(cleaned) != before_keys


def _batch_wiki_query(client: httpx.Client, page_titles: list[str]) -> dict[str, dict]:
    """Fetch Wikipedia intro extracts + canonical URLs in batches of 20 titles.

    Returns {requested_title: {"title", "wikipedia_url", "wiki_extract"}} for
    every non-missing, non-disambiguation page.
    """
    found: dict[str, dict] = {}
    for i in range(0, len(page_titles), 20):
        chunk = page_titles[i : i + 20]
        r = _get_with_retry(
            client,
            WIKI_API,
            params={
                "action": "query",
                "prop": "extracts|info|pageprops",
                "exintro": 1,
                "explaintext": 1,
                "exchars": 800,
                "inprop": "url",
                "redirects": 1,
                "format": "json",
                "titles": "|".join(chunk),
            },
        )
        q = r.json().get("query") or {}
        norm = {n["from"]: n["to"] for n in q.get("normalized") or []}
        redir = {rd["from"]: rd["to"] for rd in q.get("redirects") or []}
        pages_by_title = {}
        for page in (q.get("pages") or {}).values():
            if "missing" in page or not page.get("extract"):
                continue
            if "disambiguation" in (page.get("pageprops") or {}):
                continue
            pages_by_title[page["title"]] = {
                "title": page["title"],
                "wikipedia_url": page.get("fullurl"),
                "wiki_extract": page.get("extract"),
            }
        for req in chunk:
            cur = norm.get(req, req)
            cur = redir.get(cur, cur)
            if cur in pages_by_title:
                found[req] = pages_by_title[cur]
    return found


def fetch_wikipedia_books_batch(
    client: httpx.Client, items: list[tuple[str, str, str | None]]
) -> dict[str, dict]:
    """Batch-resolve Wikipedia pages for [(title, author, ol_title)]."""
    matched: dict[str, dict] = {}

    def _try_pass(candidates: list[tuple[str, str, str]]) -> None:
        # candidates: [(our_title, author, wiki_query_title)]
        query_titles = list({q for _, _, q in candidates if q})
        if not query_titles:
            return
        res = _batch_wiki_query(client, query_titles)
        for our_title, author, qtitle in candidates:
            if our_title in matched:
                continue
            page = res.get(qtitle)
            if not page:
                continue
            data = {
                "title": page["title"],
                "description": "",
                "extract": page["wiki_extract"],
            }
            if _is_matching_book_page(data, our_title, author) or (
                qtitle != our_title and _is_matching_book_page(data, qtitle.split(" (")[0], author)
            ):
                matched[our_title] = {
                    "wikipedia_url": page["wikipedia_url"],
                    "wiki_extract": page["wiki_extract"],
                }

    # Pass 1: exact title (+ OL canonical title when different, e.g. US/UK spelling)
    p1 = [(t, a, t) for t, a, _ in items]
    p1 += [(t, a, olt) for t, a, olt in items if olt and olt != t]
    _try_pass(p1)

    # Pass 2: "(novel)" disambiguation for unmatched titles
    rem = [(t, a, olt) for t, a, olt in items if t not in matched]
    p2 = [(t, a, f"{t} (novel)") for t, a, _ in rem]
    p2 += [(t, a, f"{t} (book)") for t, a, _ in rem]
    _try_pass(p2)

    return matched


def collect_unique_pairs(path: Path) -> list[tuple[str, str]]:
    keyed = json.loads(path.read_text(encoding="utf-8"))
    seen: dict[tuple[str, str], None] = {}
    for hhmm in sorted(keyed):
        for e in keyed[hhmm]:
            seen.setdefault((e["title"], e["author"]), None)
    return list(seen)


def collect_ranked_books(path: Path) -> list[tuple[str, str, int]]:
    """Return [(title, author, quote_count)] sorted by quote count desc."""
    keyed = json.loads(path.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter()
    author_by_title: dict[str, str] = {}
    for quotes in keyed.values():
        for q in quotes:
            t = (q.get("title") or "").strip()
            a = (q.get("author") or "").strip()
            if not t:
                continue
            counts[t] += 1
            author_by_title.setdefault(t, a)
    return [(t, author_by_title[t], cnt) for t, cnt in counts.most_common()]


def save_books(books: dict[str, dict]) -> None:
    ordered = {k: books[k] for k in sorted(books)}
    write_json(BOOKS_JSON, ordered)


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich clock books via Open Library + Wikipedia")
    parser.add_argument("--recheck", action="store_true", help="Force re-fetch OL records")
    parser.add_argument("--limit", type=int, help="Limit OL fetch to first N missing pairs")
    parser.add_argument("--overrides", action="store_true", help="Apply sources/clock/books_overrides.json only")
    parser.add_argument("--wiki-top", type=int, help="Fetch Wikipedia URLs + extracts for top N books by quote count")
    parser.add_argument("--extracts", type=Path, help="Dump grounded book extracts to JSONL (with --wiki-top)")
    args = parser.parse_args()

    books: dict[str, dict] = {}
    if BOOKS_JSON.exists():
        books = json.loads(BOOKS_JSON.read_text(encoding="utf-8"))

    ranked_all = collect_ranked_books(CLOCK_QUOTES)
    valid_titles = {t for t, _, _ in ranked_all}
    before_n = len(books)
    books, migrated = _migrate_book_keys(books, valid_titles)
    if migrated:
        print(f"Migrated/pruned book keys: {before_n:,} -> {len(books):,}")
        save_books(books)

    headers = {"User-Agent": USER_AGENT}
    overrides = (
        json.loads(OVERRIDES_JSON.read_text(encoding="utf-8"))
        if OVERRIDES_JSON.exists()
        else {}
    )

    if args.overrides or (not args.wiki_top and overrides):
        todo_ov = [
            (t, cfg)
            for t, cfg in overrides.items()
            if args.recheck
            or (books.get(t) or {}).get("openlibrary_id") != cfg["openlibrary_id"]
        ]
        if todo_ov:
            print(f"Applying {len(todo_ov)} override(s) from {OVERRIDES_JSON.name}...")
            with httpx.Client(timeout=TIMEOUT, headers=headers, follow_redirects=True) as client:
                for t, cfg in todo_ov:
                    try:
                        rec = enrich_from_olid(client, t, cfg["author"], cfg["openlibrary_id"])
                        books[t] = _merge_preserved(rec, books.get(t))
                        print(f"  + {t} ({cfg['openlibrary_id']})")
                    except (httpx.HTTPError, ValueError, RuntimeError) as exc:
                        print(f"  WARN override {t}: {exc}")
            save_books(books)
        if args.overrides and not args.wiki_top:
            return

    if args.wiki_top:
        ranked = collect_ranked_books(CLOCK_QUOTES)[: args.wiki_top]
        print(f"Batch-fetching Wikipedia metadata for top {len(ranked)} books...")
        items = [
            (t, a, (books.get(t) or {}).get("title"))
            for t, a, _ in ranked
        ]
        with httpx.Client(timeout=TIMEOUT, headers=headers, follow_redirects=True) as client:
            wiki_map = fetch_wikipedia_books_batch(client, items)

        extract_rows: list[dict] = []
        for t, a, cnt in ranked:
            wiki = wiki_map.get(t) or {}
            rec = books.get(t)
            if rec is None and wiki.get("wikipedia_url"):
                rec = {"title": t, "author": a, "wikipedia_url": wiki["wikipedia_url"]}
                books[t] = rec
            elif rec is not None and wiki.get("wikipedia_url"):
                rec["wikipedia_url"] = wiki["wikipedia_url"]

            if args.extracts and (wiki.get("wiki_extract") or (rec and rec.get("description"))):
                extract_rows.append(
                    {
                        "title": t,
                        "author": a,
                        "quote_count": cnt,
                        "first_publish_year": rec.get("first_publish_year") if rec else None,
                        "first_sentence": rec.get("first_sentence") if rec else None,
                        "wikipedia_url": wiki.get("wikipedia_url") or (rec.get("wikipedia_url") if rec else None),
                        "wiki_extract": wiki.get("wiki_extract"),
                        "ol_description": (rec.get("description") or "")[:900] if rec else None,
                    }
                )

        save_books(books)
        with_wiki = sum(1 for v in books.values() if v.get("wikipedia_url"))
        print(f"dist/books.json: {len(books):,} entries (wikipedia={with_wiki:,})")
        if args.extracts:
            extract_rows.sort(key=lambda r: (-r["quote_count"], r["title"]))
            args.extracts.parent.mkdir(parents=True, exist_ok=True)
            args.extracts.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in extract_rows) + "\n",
                encoding="utf-8",
            )
            print(f"wrote {len(extract_rows)} grounded book extracts -> {args.extracts}")
        return

    pairs = collect_unique_pairs(CLOCK_QUOTES)
    print(f"Unique (title, author) pairs in clock-quotes.json: {len(pairs):,}")

    seen_pairs = {
        (title, b["lookup"]["from_author"])
        for title, b in books.items()
        if b.get("lookup") and b["lookup"].get("from_author")
    }
    todo = [
        p
        for p in (pairs if args.recheck else [p for p in pairs if p not in seen_pairs])
        if p[0] not in overrides
    ]
    if args.limit:
        todo = todo[: args.limit]

    print(f"Already enriched: {len(seen_pairs):,}")
    print(f"To fetch: {len(todo):,}")
    if not todo:
        save_books(books)
        return

    misses: list[tuple[str, str, str]] = []
    with (
        httpx.Client(timeout=TIMEOUT, headers=headers) as client,
        ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool,
    ):
        futures = {pool.submit(enrich_one, client, t, a): (t, a) for t, a in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            t, a = futures[fut]
            try:
                book = fut.result()
            except (httpx.HTTPError, ValueError, RuntimeError) as e:
                misses.append((t, a, f"{type(e).__name__}: {e}"))
                book = None
            if book is None:
                if not any(m[:2] == (t, a) for m in misses):
                    misses.append((t, a, "no confident match"))
            else:
                existing = books.get(t)
                if existing and existing.get("openlibrary_id") and existing["openlibrary_id"] != book["openlibrary_id"]:
                    misses.append((
                        t, a,
                        f"title collision (existing maps to {existing['openlibrary_id']}, this maps to {book['openlibrary_id']})",
                    ))
                books[t] = _merge_preserved(book, existing)
            if i % 50 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} processed, {len(misses)} misses so far")

    save_books(books)
    if misses:
        MISSES_TXT.write_text(
            "\n".join(f"{t}\t{a}\t{r}" for t, a, r in misses) + "\n",
            encoding="utf-8",
        )

    print(f"\nbooks.json: {len(books):,} entries")
    print(f"misses logged: {len(misses):,}" + (f" → {MISSES_TXT.name}" if misses else ""))


if __name__ == "__main__":
    main()
