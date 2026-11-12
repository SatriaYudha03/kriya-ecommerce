"""Muat data/kb/{id,en}/*.md menjadi SQL upsert untuk tabel kb_articles (migrasi 014).

Satu baris per bagian `### Judul {#slug}`, per bahasa. ref = "<file>#<slug>" (identik
antar bahasa). Idempoten: INSERT ... ON CONFLICT (ref, locale) DO UPDATE.

Pemakaian:
    python data/scripts/load_kb.py > kb_load.sql      # lalu jalankan SQL-nya (psql / MCP execute_sql)
    python data/scripts/load_kb.py --check            # hanya validasi paritas id/en
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

KB_DIR = Path(__file__).resolve().parents[1] / "kb"
LOCALES: tuple[str, ...] = ("id", "en")
TYPE_BY_FILE: dict[str, str] = {"faq": "faq", "policies": "policy"}

H2 = re.compile(r"^##\s+(.+?)\s*$")
H3 = re.compile(r"^###\s+(.+?)\s*\{#([a-z0-9-]+)\}\s*$")


@dataclass(frozen=True)
class Article:
    type: str
    ref: str
    locale: str
    title: str
    body: str
    tags: tuple[str, ...]


def parse_file(path: Path, locale: str) -> list[Article]:
    kb_type = TYPE_BY_FILE[path.stem]
    articles: list[Article] = []
    group = ""
    title = ""
    slug = ""
    lines: list[str] = []

    def flush() -> None:
        if slug:
            body = "\n".join(lines).strip()
            if not body:
                raise ValueError(f"{path}: bagian '{slug}' kosong")
            articles.append(
                Article(kb_type, f"{path.stem}#{slug}", locale, title, body, (group,) if group else ())
            )

    for line in path.read_text(encoding="utf-8").splitlines():
        h3 = H3.match(line)
        h2 = H2.match(line)
        if h3:
            flush()
            title, slug, lines = h3.group(1), h3.group(2), []
        elif line.startswith("### "):
            raise ValueError(f"{path}: heading ### tanpa {{#slug}}: {line!r}")
        elif h2:
            flush()
            slug, lines = "", []
            group = h2.group(1)
        elif slug:
            lines.append(line)
    flush()
    return articles


def load_all() -> list[Article]:
    articles: list[Article] = []
    for locale in LOCALES:
        for path in sorted((KB_DIR / locale).glob("*.md")):
            articles.extend(parse_file(path, locale))
    return articles


def check_parity(articles: list[Article]) -> list[str]:
    refs = {loc: {a.ref for a in articles if a.locale == loc} for loc in LOCALES}
    errors: list[str] = []
    for loc in LOCALES:
        other = next(o for o in LOCALES if o != loc)
        for ref in sorted(refs[loc] - refs[other]):
            errors.append(f"{ref} ada di '{loc}' tapi tidak di '{other}'")
    return errors


def sql_text(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def to_sql(articles: list[Article]) -> str:
    out = ["-- Dihasilkan data/scripts/load_kb.py — jangan edit manual", "BEGIN;"]
    for a in articles:
        tags = "ARRAY[" + ",".join(sql_text(t) for t in a.tags) + "]::text[]"
        out.append(
            "INSERT INTO kb_articles (type, ref, locale, title, body, tags) VALUES "
            f"({sql_text(a.type)}, {sql_text(a.ref)}, {sql_text(a.locale)}, "
            f"{sql_text(a.title)}, {sql_text(a.body)}, {tags}) "
            "ON CONFLICT (ref, locale) DO UPDATE SET type = EXCLUDED.type, "
            "title = EXCLUDED.title, body = EXCLUDED.body, tags = EXCLUDED.tags, updated_at = now();"
        )
    out.append("COMMIT;")
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validasi saja, tanpa cetak SQL")
    args = parser.parse_args()

    articles = load_all()
    errors = check_parity(articles)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if args.check:
        per = {loc: sum(1 for a in articles if a.locale == loc) for loc in LOCALES}
        print(f"OK: {per}", file=sys.stderr)
        return 0
    sys.stdout.buffer.write(to_sql(articles).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
