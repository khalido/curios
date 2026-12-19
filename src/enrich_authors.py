"""Enrich clock quote authors with Open Library + Wikipedia metadata.

Idempotent: walks `dist/clock-quotes.json` for unique authors (ordered by quote
frequency so `--top N` covers the highest-impact authors first), looks each up
on Open Library and Wikipedia, and writes `dist/authors.json` keyed by author
name. Preserves existing distilled `blurb` / `tidbit` fields across reruns.

Key safeguards:
- Batched MediaWiki `action=query` (20 titles/req) avoids REST 429 rate limits.
- Tries spaced initials (`J.K. Rowling` → `J. K. Rowling`) and honorific-free
  names (`Sir Arthur Conan Doyle` → `Arthur Conan Doyle`) plus a search
  fallback for diacritics (`Jo Nesbo` → `Jo Nesbø`).
- Homonym guard on Open Library: picks highest book-overlap + `work_count`, and
  drops OL records whose birth year disagrees with Wikipedia by >2 years.

Usage:
    uv run python src/enrich_authors.py                      # enrich all authors
    uv run python src/enrich_authors.py --top 300
    uv run python src/enrich_authors.py --extracts-missing-blurb /tmp/missing.jsonl
    uv run python src/enrich_authors.py --recheck --top 50
"""

import argparse
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

from common import DIST_DIR, normalize_for_key, write_json

CLOCK_QUOTES = DIST_DIR / "clock-quotes.json"
AUTHORS_JSON = DIST_DIR / "authors.json"

OL_BASE = "https://openlibrary.org"
WIKI_API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "curios-enrich/0.1 (https://github.com/khalido/curios)"
TIMEOUT = httpx.Timeout(connect=5.0, read=20.0, write=5.0, pool=5.0)
MAX_WORKERS = 5

_WRITER_HINT_RE = re.compile(
    r"\b(author|writer|novelist|poet|playwright|dramatist|essayist|journalist|"
    r"historian|philosopher|biographer|screenwriter|storyteller|literary|"
    r"fiction|novel|novels|books|memoir|short stories|comics|cartoonist|"
    r"scientist|physicist|economist|politician|statesman|humourist|humorist|"
    r"satirist|critic|translator|columnist|professor|academic)\b",
    re.IGNORECASE,
)

_HONORIFIC_RE = re.compile(r"^(Sir|Dame|Dr\.?|Lord|Lady|Baroness|Rev\.?)\s+", re.IGNORECASE)


def _name_parts(s: str) -> list[str]:
    clean = "".join(
        ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch)
    ).lower()
    clean = _HONORIFIC_RE.sub("", clean)
    return re.findall(r"[a-z]+", clean)


def _name_matches(our_name: str, cand_name: str) -> bool:
    """Require surname match AND first-name or initial match (prevents surname-only homonyms)."""
    ours = _name_parts(our_name)
    cands = _name_parts(cand_name)
    if not ours or not cands:
        return False
    # Surname must appear in candidate
    if ours[-1] not in cands:
        return False
    if len(ours) == 1:
        return len(cands) == 1
    # First name/initial must match a non-surname part of candidate
    first = ours[0]
    cand_given = cands[:-1] or cands
    if len(first) == 1:
        # Initial (e.g. "J" in "J.K. Rowling"): require matching first initial AND any 2nd initial
        if not any(g.startswith(first) for g in cand_given):
            return False
        if len(ours) >= 3 and len(ours[1]) == 1:
            return any(g.startswith(ours[1]) for g in cand_given)
        return True
    # Full given name: require exact match or common prefix >= 3 chars (e.g. Rob/Robert, Dan/Daniel)
    return any(
        g == first or (len(g) >= 3 and (g.startswith(first[:3]) or first.startswith(g[:3])))
        for g in cand_given
    )


def _get_with_retry(client: httpx.Client, url: str, params: dict, retries: int = 3):
    for attempt in range(retries):
        r = client.get(url, params=params)
        if r.status_code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
            time.sleep(1.5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"failed after {retries} retries: {url}")


def collect_authors(path: Path) -> list[tuple[str, int, list[str]]]:
    """Return [(author, quote_count, top_clock_books)] sorted by quote count desc."""
    keyed = json.loads(path.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter()
    books_by_author: dict[str, Counter[str]] = defaultdict(Counter)
    for quotes in keyed.values():
        for q in quotes:
            author = (q.get("author") or "").strip()
            title = (q.get("title") or "").strip()
            if not author or author.lower() in ("unknown", "anonymous"):
                continue
            counts[author] += 1
            if title:
                books_by_author[author][title] += 1
    out = []
    for author, cnt in counts.most_common():
        top_books = [t for t, _ in books_by_author[author].most_common(5)]
        out.append((author, cnt, top_books))
    return out


def fetch_openlibrary_author(
    client: httpx.Client, author: str, clock_books: list[str]
) -> dict:
    try:
        r = _get_with_retry(
            client,
            f"{OL_BASE}/search/authors.json",
            params={"q": _HONORIFIC_RE.sub("", author), "limit": 8},
        )
        docs = r.json().get("docs", [])
    except (httpx.HTTPError, ValueError, RuntimeError):
        return {}

    book_keys = {normalize_for_key(b) for b in clock_books if b}
    best = None
    best_score = -1.0
    for d in docs:
        name = d.get("name", "")
        if not _name_matches(author, name):
            continue
        score = float(min(d.get("work_count") or 0, 500))
        tw = normalize_for_key(d.get("top_work") or "")
        if tw and any(tw in bk or bk in tw for bk in book_keys if len(bk) >= 5):
            score += 1000.0
        if score > best_score:
            best, best_score = d, score
    if not best:
        return {}

    olid = best.get("key", "").rsplit("/", 1)[-1]
    if not olid:
        return {}
    return {
        "openlibrary_id": olid,
        "openlibrary_url": f"{OL_BASE}/authors/{olid}",
        "birth_date": best.get("birth_date"),
        "death_date": best.get("death_date"),
        "top_work": best.get("top_work"),
    }


def _is_matching_author_page(
    data: dict, author: str, clock_books: list[str]
) -> bool:
    title = re.sub(r"\s*\([^)]*\)$", "", data.get("title") or "")
    if not _name_matches(author, title):
        return False
    blob = f"{data.get('description') or ''} {data.get('extract') or ''}"
    blob_low = blob.lower()
    if any(b.lower() in blob_low for b in clock_books if len(b) >= 5):
        return True
    return bool(_WRITER_HINT_RE.search(blob))


def _query_wiki_titles(client: httpx.Client, titles: list[str]) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for i in range(0, len(titles), 20):
        chunk = titles[i : i + 20]
        try:
            r = _get_with_retry(
                client,
                WIKI_API,
                params={
                    "action": "query",
                    "prop": "extracts|info|pageimages|pageprops",
                    "exintro": 1,
                    "explaintext": 1,
                    "exchars": 800,
                    "inprop": "url",
                    "piprop": "thumbnail",
                    "pithumbsize": 300,
                    "redirects": 1,
                    "format": "json",
                    "titles": "|".join(chunk),
                },
            )
            q = r.json().get("query") or {}
        except (httpx.HTTPError, ValueError, RuntimeError) as exc:
            print(f"  WARN wiki batch {i // 20 + 1}: {exc}")
            continue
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
                "photo_url": (page.get("thumbnail") or {}).get("source"),
                "wiki_extract": page.get("extract"),
            }
        for req in chunk:
            cur = redir.get(norm.get(req, req), norm.get(req, req))
            if cur in pages_by_title:
                found[req] = pages_by_title[cur]
    return found


def _wiki_name_variants(author: str) -> list[str]:
    variants = [author]
    no_hon = _HONORIFIC_RE.sub("", author)
    if no_hon != author:
        variants.append(no_hon)
    # Wikipedia uses spaced initials ("J. K. Rowling", "J. R. R. Tolkien")
    spaced = re.sub(r"\b([A-Z])\.(?=[A-Z]\.)", r"\1. ", no_hon)
    if spaced not in variants:
        variants.append(spaced)
    return variants


def _batch_wiki_authors(
    client: httpx.Client, items: list[tuple[str, list[str]]]
) -> dict[str, dict]:
    """Batch-fetch Wikipedia extracts, URLs, and thumbnails for authors."""
    matched: dict[str, dict] = {}

    def _run_pass(cands: list[tuple[str, str, list[str]]]) -> None:
        titles = list({q for _, q, _ in cands if q})
        if not titles:
            return
        found = _query_wiki_titles(client, titles)
        for author, qtitle, books in cands:
            if author in matched:
                continue
            page = found.get(qtitle)
            if not page:
                continue
            data = {"title": page["title"], "description": "", "extract": page["wiki_extract"]}
            if _is_matching_author_page(data, author, books):
                matched[author] = page

    # Pass 1: exact name, honorific-stripped, and spaced initials
    p1 = [(a, v, books) for a, books in items for v in _wiki_name_variants(a)]
    _run_pass(p1)

    # Pass 2: disambiguated titles for misses
    rem = [(a, books) for a, books in items if a not in matched]
    if rem:
        p2 = []
        for a, books in rem:
            base = _wiki_name_variants(a)[-1]
            for suf in ("(author)", "(writer)", "(novelist)"):
                p2.append((a, f"{base} {suf}", books))
        _run_pass(p2)

    # Pass 3: search API fallback for remaining misses (catches diacritics like Jo Nesbø)
    rem = [(a, books) for a, books in items if a not in matched]
    if rem:
        search_cands: list[tuple[str, str, list[str]]] = []

        def _search_one(item: tuple[str, list[str]]) -> list[tuple[str, str, list[str]]]:
            a, books = item
            try:
                r = _get_with_retry(
                    client,
                    WIKI_API,
                    params={
                        "action": "query",
                        "list": "search",
                        "srsearch": f"{_HONORIFIC_RE.sub('', a)} author",
                        "srlimit": 3,
                        "format": "json",
                    },
                )
                hits = r.json().get("query", {}).get("search", [])
            except (httpx.HTTPError, ValueError, RuntimeError):
                return []
            out = []
            for h in hits:
                t = h.get("title", "")
                if _name_matches(a, re.sub(r"\s*\([^)]*\)$", "", t)):
                    out.append((a, t, books))
            return out

        with ThreadPoolExecutor(max_workers=4) as pool:
            for res in pool.map(_search_one, rem):
                search_cands.extend(res)
        if search_cands:
            _run_pass(search_cands)

    return matched


def _birth_year(text: str | None) -> int | None:
    m = re.search(r"\b(1[4-9]\d{2}|20[0-2]\d)\b", str(text or ""))
    return int(m.group(1)) if m else None


def _wiki_years(extract: str | None) -> str | None:
    """Parse lifespan years from a Wikipedia lead sentence."""
    if not extract:
        return None
    head = extract[:240]
    m = re.search(
        r"\([^)]*?\b(1[4-9]\d{2}|20\d{2})\b[^)]*?[–\-—][^)]*?\b(1[4-9]\d{2}|20\d{2})\b",
        head,
    )
    if m:
        return f"{m.group(1)}–{m.group(2)}"
    m = re.search(r"\([^)]*?\bborn\b[^)]*?\b(1[89]\d{2}|20\d{2})\b", head, re.IGNORECASE)
    if m:
        return f"b. {m.group(1)}"
    return None


def _format_years(birth: str | None, death: str | None) -> str | None:
    bm = re.search(r"\b(1[4-9]\d{2}|20\d{2})\b", str(birth or ""))
    dm = re.search(r"\b(1[4-9]\d{2}|20\d{2})\b", str(death or ""))
    if bm and dm:
        return f"{bm.group(1)}–{dm.group(1)}"
    if bm:
        return f"b. {bm.group(1)}"
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich clock authors via OL + Wikipedia")
    parser.add_argument("--top", type=int, help="Enrich top N authors by quote count (default: all)")
    parser.add_argument("--recheck", action="store_true", help="Re-fetch Open Library records")
    parser.add_argument("--extracts", type=Path, help="Dump grounded Wikipedia extracts for all target authors")
    parser.add_argument(
        "--extracts-missing-blurb",
        type=Path,
        help="Dump grounded Wikipedia extracts ONLY for target authors lacking a blurb",
    )
    args = parser.parse_args()

    authors: dict[str, dict] = {}
    if AUTHORS_JSON.exists():
        authors = json.loads(AUTHORS_JSON.read_text(encoding="utf-8"))

    ranked = collect_authors(CLOCK_QUOTES)
    valid_names = {a for a, _, _ in ranked}
    # Migrate/prune any orphaned keys after clock.py author normalization
    if authors:
        orphans = {normalize_for_key(k): (k, v) for k, v in authors.items() if k not in valid_names}
        for a in valid_names:
            nk = normalize_for_key(a)
            if nk in orphans:
                old_k, old_v = orphans[nk]
                if a not in authors:
                    old_v["name"] = a
                    authors[a] = old_v
                else:
                    for field in ("blurb", "tidbit", "wikipedia_url", "photo_url", "years"):
                        if old_v.get(field) and not authors[a].get(field):
                            authors[a][field] = old_v[field]
                authors.pop(old_k, None)
        authors = {k: v for k, v in authors.items() if k in valid_names}

    if args.top:
        ranked = ranked[: args.top]

    todo_ol = [
        item
        for item in ranked
        if args.recheck or item[0] not in authors or not authors[item[0]].get("openlibrary_id")
    ]
    print(f"Target authors: {len(ranked)} | Open Library to fetch: {len(todo_ol)}")

    ol_births: dict[str, int] = {}
    homonyms_cleaned = 0
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(timeout=TIMEOUT, headers=headers, follow_redirects=True) as client:
        if todo_ol:
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
                futs = {
                    pool.submit(fetch_openlibrary_author, client, a, books): (a, cnt, books)
                    for a, cnt, books in todo_ol
                }
                for i, fut in enumerate(as_completed(futs), 1):
                    a, cnt, books = futs[fut]
                    ol = {}
                    try:
                        ol = fut.result()
                    except (httpx.HTTPError, ValueError, RuntimeError) as exc:
                        print(f"  WARN OL {a}: {exc}")
                    rec = authors.get(a) or {}
                    rec["name"] = a
                    rec["quote_count"] = cnt
                    rec["books_in_clock"] = books

                    # Guard against OL matching a homonym when we already have Wikipedia years
                    ol_by = _birth_year(ol.get("birth_date"))
                    existing_by = _birth_year(rec.get("years"))
                    if ol_by and existing_by and abs(ol_by - existing_by) > 2:
                        homonyms_cleaned += 1
                    else:
                        if ol_by:
                            ol_births[a] = ol_by
                        if ol.get("openlibrary_id"):
                            rec["openlibrary_id"] = ol["openlibrary_id"]
                            rec["openlibrary_url"] = ol["openlibrary_url"]
                        years = _format_years(ol.get("birth_date"), ol.get("death_date"))
                        if years and not rec.get("years"):
                            rec["years"] = years
                        if ol.get("top_work"):
                            rec["top_work"] = ol["top_work"]
                    authors[a] = rec
                    if i % 100 == 0 or i == len(todo_ol):
                        print(f"  OL {i}/{len(todo_ol)} processed", flush=True)

        # Fetch Wikipedia for anyone missing wiki_url OR when extracts are requested
        need_wiki = [
            (a, books)
            for a, _, books in ranked
            if args.recheck
            or not (authors.get(a) or {}).get("wikipedia_url")
            or args.extracts
            or (args.extracts_missing_blurb and not (authors.get(a) or {}).get("blurb"))
        ]
        print(f"Batch-fetching Wikipedia metadata for {len(need_wiki)} authors...", flush=True)
        wiki_map = _batch_wiki_authors(client, need_wiki)

    extract_rows: list[dict] = []
    for a, cnt, books in ranked:
        rec = authors.setdefault(a, {"name": a, "quote_count": cnt, "books_in_clock": books})
        rec["quote_count"] = cnt
        rec["books_in_clock"] = books
        wiki = wiki_map.get(a) or {}
        if wiki.get("wikipedia_url"):
            rec["wikipedia_url"] = wiki["wikipedia_url"]
        if wiki.get("photo_url") and not rec.get("photo_url"):
            rec["photo_url"] = wiki["photo_url"]
        wy = _wiki_years(wiki.get("wiki_extract"))
        if wy:
            # Guard against Open Library matching a homonym fetched in this run
            ol_by = ol_births.get(a) or _birth_year(rec.get("years"))
            wk_by = _birth_year(wy)
            if ol_by and wk_by and abs(ol_by - wk_by) > 2:
                for k in ("openlibrary_id", "openlibrary_url", "top_work"):
                    rec.pop(k, None)
                homonyms_cleaned += 1
            rec["years"] = wy

        want_extract = bool(args.extracts) or (
            bool(args.extracts_missing_blurb) and not rec.get("blurb")
        )
        if want_extract and wiki.get("wiki_extract"):
            extract_rows.append(
                {
                    "author": a,
                    "quote_count": cnt,
                    "books_in_clock": books,
                    "years": rec.get("years"),
                    "top_work": rec.get("top_work"),
                    "wikipedia_url": rec.get("wikipedia_url"),
                    "extract": wiki["wiki_extract"],
                }
            )

    ordered = {k: authors[k] for k in sorted(authors)}
    write_json(AUTHORS_JSON, ordered)
    with_wiki = sum(1 for v in ordered.values() if v.get("wikipedia_url"))
    with_ol = sum(1 for v in ordered.values() if v.get("openlibrary_url"))
    with_blurb = sum(1 for v in ordered.values() if v.get("blurb"))
    print(
        f"dist/authors.json: {len(ordered)} authors "
        f"(wikipedia={with_wiki}, openlibrary={with_ol}, blurbs={with_blurb}, "
        f"homonyms_cleaned={homonyms_cleaned})"
    )

    out_extracts = args.extracts or args.extracts_missing_blurb
    if out_extracts:
        extract_rows.sort(key=lambda r: (-r["quote_count"], r["author"]))
        out_extracts.parent.mkdir(parents=True, exist_ok=True)
        out_extracts.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in extract_rows) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {len(extract_rows)} grounded extracts -> {out_extracts}")


if __name__ == "__main__":
    main()
