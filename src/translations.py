"""List our own translations and say which ones are worth redoing.

Each translation sits beside its original: `<slug>.<lang>.md` and
`<slug>.en.md`, under `sources/story/<author>/`. The English records what made
it: `model`, `prompt`, `prompt_version`, `source_revision` and `date`. A
translation is out of date when its prompt or its original has changed since.

`prompt` is the language's own prompt where there is one, or the general one.
`prompt_version` is a hash of the rules in both, from the first `##` heading of
each. Old wordings are in git.

Usage:
    uv run python src/translations.py           # the list, with anything stale or broken
    uv run python src/translations.py --version prompts/translate-urdu.md   # the hash to record
"""

import hashlib
import re
import sys
from pathlib import Path

from common import ROOT, SOURCES_DIR

GENERAL = ROOT / "prompts/translate.md"


def prompt_version(path: Path) -> str:
    """One hash over the general rules and, if `path` is a language's own, those too."""
    # The list of writers grows with each one, and says nothing about the others.
    texts = [p.read_text(encoding="utf-8").split("\n## Writers")[0] for p in dict.fromkeys([GENERAL, path])]
    return hashlib.sha256("".join(t[t.index("\n## ") :] for t in texts).encode()).hexdigest()[:12]


def read(path: Path) -> tuple[dict[str, str], list[str], dict[str, str]]:
    """Frontmatter (top-level `key: value` lines), paragraphs, and footnotes."""
    _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    meta = dict(re.findall(r"^(\w+): *(.*)$", front, re.MULTILINE))
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]
    notes = {m[1]: m[2] for b in blocks for m in re.finditer(r"^\[\^(\w+)\]: *(.+)$", b, re.MULTILINE)}
    return meta, [b for b in blocks if not b.startswith("[^")], notes


def problems(path: Path) -> list[str]:
    meta, paragraphs, notes = read(path)
    original = path.parent / meta["translated_from"]
    source, original_paragraphs, _ = read(original)
    out = []
    if not meta.get("model"):
        out.append("model not recorded")
    if not meta.get("prompt_version"):
        out.append("prompt version not recorded")
    elif meta["prompt_version"] != prompt_version(ROOT / meta["prompt"]):
        out.append("prompt has changed since")
    if meta["source_revision"] != source["source_revision"]:
        out.append("original has changed since")
    if len(paragraphs) != len(original_paragraphs):
        out.append(f"{len(paragraphs)} paragraphs, original has {len(original_paragraphs)}")
    used = set(re.findall(r"\[\^(\w+)\]", "\n".join(paragraphs)))
    if used != set(notes):
        out.append(f"footnotes don't match: {sorted(used ^ set(notes))}")
    return out


def main() -> None:
    if sys.argv[1:2] == ["--version"]:
        print(prompt_version(ROOT / sys.argv[2]))
        return
    files = sorted(SOURCES_DIR.glob("story/*/*.en.md"))
    for path in files:
        meta, paragraphs, _ = read(path)
        words = sum(len(p.split()) for p in paragraphs)
        print(f"{path.stem.removesuffix('.en')}: {meta['pass']}, {words} words, {'; '.join(problems(path)) or 'up to date'}")
    done = {p.name.removesuffix(".en.md") for p in files}
    for path in sorted(SOURCES_DIR.glob("story/*/*.??.md")):
        if (slug := path.name.rsplit(".", 2)[0]) not in done:
            print(f"{slug}: not translated yet")
    if not files:
        sys.exit("no translations found")


if __name__ == "__main__":
    main()
