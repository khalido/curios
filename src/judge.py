"""Decision-model triage runner for flat datasets, backed by `ko decide` (Jev).

Questions, fields, and keep/drop thresholds live in `decisions/<type>.json`
(data, not code). Every probability is stored in
`decisions/<type>-judgments.jsonl` with the exact model id and a hash of the
question, so thresholds can move without re-querying Jev and reruns only ask
about new or edited entries.

Errors from `ko decide` are logged and left unscored — never auto-dropped.

Usage:
    uv run python src/judge.py puzzle                  # judge new/changed entries
    uv run python src/judge.py puzzle --report         # report from stored scores
    uv run python src/judge.py puzzle --only solvable_from_text
    uv run python src/judge.py puzzle --input staging.jsonl
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import flat
from common import ROOT, SOURCES_DIR, clean_text, normalize_for_key

DECISIONS_DIR = ROOT / "decisions"


def question_hash(q: dict) -> str:
    payload = {
        "kind": q["kind"],
        "question": q["question"],
        "options": q.get("options"),
        "fields": q["fields"],
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def entry_key(entry: dict, text_field: str) -> str:
    return normalize_for_key(clean_text(str(entry[text_field])))[:120]


def text_field_for(type_name: str, config: dict) -> str:
    if type_name in flat.TYPES:
        return flat.TYPES[type_name]["text"]
    return config.get("text") or config["questions"][0]["fields"][0]


def load_entries(
    type_name: str, config: dict, input_path: Path | None
) -> list[tuple[str, dict]]:
    text_field = text_field_for(type_name, config)
    if input_path:
        files = [input_path]
    elif type_name in flat.TYPES:
        files = sorted((SOURCES_DIR / type_name).glob("*.jsonl"))
    else:
        sys.exit(f"type {type_name!r} is not a flat dataset — pass --input <file.jsonl>")
    rows: list[tuple[str, dict]] = []
    seen: set[str] = set()
    for path in files:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            if text_field not in entry:
                sys.exit(f"FAIL: {path.name}:{lineno} missing {text_field!r}")
            key = entry_key(entry, text_field)
            if key in seen:
                continue
            seen.add(key)
            rows.append((key, entry))
    return rows


def load_judgments(path: Path) -> dict[tuple[str, str, str], dict]:
    """Load stored judgments keyed by (entry_key, question_id, question_hash)."""
    store: dict[tuple[str, str, str], dict] = {}
    if not path.exists():
        return store
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        store[(rec["key"], rec["question_id"], rec["question_hash"])] = rec
    return store


def append_judgments(path: Path, records: list[dict]) -> None:
    if not records:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def run_ko_decide(
    q: dict,
    items: list[tuple[str, dict]],
    model: str,
) -> list[dict]:
    """Call `ko decide --each --json` for one question over trimmed rows.

    Returns a list of judgment records for every item that got a valid answer.
    Errors are reported to stderr and omitted (treated as 'no score').
    """
    fields = q["fields"]
    payload = []
    index_to_key: dict[int, tuple[str, str]] = {}
    for i, (key, entry) in enumerate(items):
        # Skip rows that lack a required context field (e.g. `excerpt` or `answer`)
        if any(not entry.get(f) for f in fields):
            continue
        row = {"_i": i}
        for f in fields:
            row[f] = entry[f]
        payload.append(row)
        preview = clean_text(str(entry[fields[0]]))[:80]
        index_to_key[i] = (key, preview)

    if not payload:
        return []

    cmd = ["ko", "decide", q["question"], "--each", "--json", "-m", model]
    kind = q["kind"]
    if kind == "choice":
        cmd.extend(["--choice", q["options"]])
    elif kind == "score":
        cmd.extend(["--score", q["options"]])
    elif kind == "tags":
        cmd.extend(["--tags", q["options"]])
    elif kind != "yes_no":
        sys.exit(f"unknown question kind {kind!r}")

    if len(payload) > 200:
        cmd.append("--yes")

    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        print("WARN: `ko` CLI not found on PATH — leaving unscored", file=sys.stderr)
        return []

    if proc.returncode != 0 or not proc.stdout.strip():
        print(
            f"WARN: ko decide failed for {q['id']} (rc={proc.returncode}): "
            f"{proc.stderr.strip()}",
            file=sys.stderr,
        )
        return []

    try:
        results = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        print(
            f"WARN: invalid JSON from ko decide for {q['id']}: {exc}",
            file=sys.stderr,
        )
        return []

    qhash = question_hash(q)
    records: list[dict] = []
    for item in results:
        row = item.get("row") or {}
        dec = item.get("decision")
        idx = row.get("_i")
        if idx not in index_to_key or not isinstance(dec, dict):
            continue
        if dec.get("answer") is None and not dec.get("probabilities"):
            continue
        key, preview = index_to_key[idx]
        records.append(
            {
                "key": key,
                "question_id": q["id"],
                "question_hash": qhash,
                "model": dec.get("model") or model,
                "kind": dec.get("kind") or kind,
                "answer": dec.get("answer"),
                "probabilities": dec.get("probabilities") or {},
                "confidence": dec.get("confidence"),
                "level": dec.get("level"),
                "placed_by": "model",
                "preview": preview,
            }
        )
    return records


def print_report(
    type_name: str,
    config: dict,
    entries: list[tuple[str, dict]],
    store: dict[tuple[str, str, str], dict],
) -> None:
    text_field = text_field_for(type_name, config)
    questions = config["questions"]
    qhashes = {q["id"]: question_hash(q) for q in questions}

    keeps: list[tuple[dict, dict]] = []
    drops: list[tuple[dict, dict, list[str]]] = []
    reviews: list[tuple[dict, dict, list[str]]] = []
    unscored: list[tuple[dict, dict]] = []

    for key, entry in entries:
        scores: dict[str, object] = {}
        drop_reasons: list[str] = []
        review_reasons: list[str] = []
        missing_any = False

        for q in questions:
            qid = q["id"]
            rec = store.get((key, qid, qhashes[qid]))
            if rec is None:
                scores[qid] = None
                if all(entry.get(f) for f in q["fields"]):
                    missing_any = True
                continue
            if q["kind"] == "yes_no":
                if not isinstance(rec.get("answer"), (int, float)):
                    scores[qid] = None
                    if all(entry.get(f) for f in q["fields"]):
                        missing_any = True
                    continue
                p = float(rec["answer"])
                scores[qid] = p
                if p <= q["drop"]:
                    drop_reasons.append(f"{qid}={p:.2f}")
                elif p < q["keep"]:
                    review_reasons.append(f"{qid}={p:.2f}")
            else:
                scores[qid] = rec.get("answer") or rec.get("probabilities")

        if drop_reasons:
            drops.append((entry, scores, drop_reasons))
        elif review_reasons:
            reviews.append((entry, scores, review_reasons))
        elif missing_any:
            unscored.append((entry, scores))
        else:
            keeps.append((entry, scores))

    print(
        f"\n{type_name} triage ({len(entries)} entries): "
        f"keep={len(keeps)}  review={len(reviews)}  "
        f"drop={len(drops)}  unscored={len(unscored)}"
    )

    if drops:
        print("\n--- DROP (below low threshold) ---")
        for entry, scores, reasons in drops:
            cat = entry.get("category", "-")
            text = clean_text(str(entry[text_field]))
            print(f"  [{cat:<8}] ({len(text):3d}c) {', '.join(reasons)} | {text[:90]}")

    if reviews:
        print("\n--- REVIEW (middle band for KO) ---")
        for entry, scores, reasons in reviews:
            cat = entry.get("category", "-")
            text = clean_text(str(entry[text_field]))
            print(f"  [{cat:<8}] ({len(text):3d}c) {', '.join(reasons)} | {text[:90]}")

    if unscored:
        print(f"\n--- UNSCORED ({len(unscored)} entries missing scores) ---")


def main() -> None:
    parser = argparse.ArgumentParser(description="Judge dataset candidates with ko decide (Jev)")
    parser.add_argument("type", help="Decision config name under decisions/<type>.json (e.g. puzzle, fact, popover)")
    parser.add_argument("--input", type=Path, help="Optional candidate JSONL instead of sources/<type>/*.jsonl")
    parser.add_argument("--only", help="Run only one question id")
    parser.add_argument("--model", help="Override model from decisions/<type>.json")
    parser.add_argument("--report", action="store_true", help="Report from stored judgments only (no calls)")
    parser.add_argument("--force", action="store_true", help="Re-judge even if already stored")
    args = parser.parse_args()

    cfg_path = DECISIONS_DIR / f"{args.type}.json"
    if not cfg_path.exists():
        sys.exit(f"no decision config at {cfg_path}")
    config = json.loads(cfg_path.read_text(encoding="utf-8"))
    model = args.model or config.get("model", "jev")

    entries = load_entries(args.type, config, args.input)
    judgments_path = DECISIONS_DIR / f"{args.type}-judgments.jsonl"
    store = load_judgments(judgments_path)

    if not args.report:
        questions = config["questions"]
        if args.only:
            questions = [q for q in questions if q["id"] == args.only]
            if not questions:
                sys.exit(f"unknown question id {args.only!r}")

        for q in questions:
            qhash = question_hash(q)
            eligible = [(k, e) for k, e in entries if all(e.get(f) for f in q["fields"])]
            todo = [
                (k, e)
                for k, e in eligible
                if args.force or (k, q["id"], qhash) not in store
            ]
            if not todo:
                print(f"{q['id']}: all {len(eligible)} eligible cached")
                continue
            print(f"{q['id']}: judging {len(todo)} entries via {model}...", flush=True)
            new_recs = run_ko_decide(q, todo, model)
            append_judgments(judgments_path, new_recs)
            for rec in new_recs:
                store[(rec["key"], rec["question_id"], rec["question_hash"])] = rec
            print(f"{q['id']}: stored {len(new_recs)}/{len(todo)} scores")

    print_report(args.type, config, entries, store)


if __name__ == "__main__":
    main()
