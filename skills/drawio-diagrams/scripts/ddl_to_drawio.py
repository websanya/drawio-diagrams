#!/usr/bin/env python3
"""Standard-library PostgreSQL/SQL DDL to editable draw.io ER diagram converter."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import replace
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import validate_drawio
from notations.er import ERColumn, ERDiagram, ERTable

__all__ = ["main", "parse_ddl"]

_CREATE_RE = re.compile(
    r"^CREATE\s+(?:(?:GLOBAL|LOCAL|TEMP|TEMPORARY|UNLOGGED)\s+)*TABLE\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>[^\s(;]+)",
    re.I,
)
_ALTER_FK_RE = re.compile(
    r"^ALTER\s+TABLE\s+(?:ONLY\s+)?(?P<src>[^\s(]+)\s+ADD\s+"
    r"(?:CONSTRAINT\s+[\w$.\-`\"\[\]]+\s+)?FOREIGN\s+KEY\s*\(\s*(?P<col>[^\s)]+)\s*\)\s*"
    r"REFERENCES\s+(?P<tgt>[^\s(]+)(?:\s*\(\s*(?P<tcol>[^\s)]+)\s*\))?",
    re.I,
)
_ALTER_PK_RE = re.compile(
    r"^ALTER\s+TABLE\s+(?:ONLY\s+)?(?P<src>[^\s(]+)\s+ADD\s+"
    r"(?:CONSTRAINT\s+[\w$.\-`\"\[\]]+\s+)?PRIMARY\s+KEY\s*\((?P<cols>[^)]+)\)",
    re.I,
)
_ALTER_UQ_RE = re.compile(
    r"^ALTER\s+TABLE\s+(?:ONLY\s+)?(?P<src>[^\s(]+)\s+ADD\s+"
    r"(?:CONSTRAINT\s+[\w$.\-`\"\[\]]+\s+)?UNIQUE\s*\((?P<cols>[^)]+)\)",
    re.I,
)
_REF_RE = re.compile(r"REFERENCES\s+(?P<tgt>[^\s(]+)(?:\s*\(\s*(?P<col>[^\s)]+)\s*\))?", re.I)
_MULTI_WORD_TYPE_RE = re.compile(
    r"^(?P<type>(?:DOUBLE\s+PRECISION|"
    r"CHARACTER\s+VARYING(?:\s*\([^)]*\))?|"
    r"TIMESTAMP(?:\s*\([^)]*\))?\s+(?:WITH|WITHOUT)\s+TIME\s+ZONE|"
    r"TIME(?:\s*\([^)]*\))?\s+(?:WITH|WITHOUT)\s+TIME\s+ZONE)"
    r"(?:\s*\[\s*\])*)",
    re.I,
)
_TYPE_RE = re.compile(r"^(?P<type>[A-Za-z_][\w$]*(?:\s*\([^)]*\))?(?:\s*\[\s*\])*)")
_NAME_RE = re.compile(r"^(?P<name>[^\s,]+)")
_CONSTRAINT_RE = re.compile(r"^CONSTRAINT\s+\S+\s+", re.I)
_TABLE_CONSTRAINT_SKIP_RE = re.compile(
    r"^(?:(?:CHECK|EXCLUDE|LIKE|INHERITS)\s*\(|(?:FULLTEXT|SPATIAL)\s+(?:KEY|INDEX)\b|(?:INDEX|KEY)\s+(?:[\w\"`.\[\]]+\s*)?\()",
    re.I,
)


def _unquote(part: str) -> str:
    if len(part) >= 2 and part[0] == part[-1] and part[0] in '"`':
        return part[1:-1]
    if len(part) >= 2 and part[0] == "[" and part[-1] == "]":
        return part[1:-1]
    return part


def _ident(raw: str) -> str:
    return ".".join(_unquote(p) for p in raw.strip().split("."))


def _strip_comments(sql: str) -> str:
    out: list[str] = []
    i, n, quote, esc_backslash = 0, len(sql), "", False
    while i < n:
        ch = sql[i]
        if quote:
            out.append(ch)
            if esc_backslash and ch == "\\":
                if i + 1 < n:
                    out.append(sql[i + 1])
                    i += 2
                    continue
                i += 1
                continue
            if ch == quote:
                if i + 1 < n and sql[i + 1] == quote:
                    out.append(quote)
                    i += 2
                    continue
                quote = ""
                esc_backslash = False
            i += 1
            continue
        if ch in ("E", "e") and i + 1 < n and sql[i + 1] == "'":
            quote = "'"
            esc_backslash = True
            out.append(ch)
            out.append("'")
            i += 2
            continue
        if ch in "'\"`":
            quote = ch
            esc_backslash = False
            out.append(ch)
            i += 1
            continue
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            while i < n and sql[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            while i < n and not (sql[i] == "*" and i + 1 < n and sql[i + 1] == "/"):
                i += 1
            i += 2
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _scan_split(text: str, sep: str) -> list[str]:
    """Split on sep at parenthesis depth 0 while respecting standard SQL quotes."""
    out: list[str] = []
    depth, quote, esc_backslash, start = 0, "", False, 0
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if quote:
            if esc_backslash and ch == "\\":
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and text[i + 1] == quote:
                    i += 2
                    continue
                quote = ""
                esc_backslash = False
            i += 1
            continue
        if ch in ("E", "e") and i + 1 < n and text[i + 1] == "'":
            quote = "'"
            esc_backslash = True
            i += 2
            continue
        if ch in "'\"`":
            quote = ch
            esc_backslash = False
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == sep and depth == 0:
            out.append(text[start:i])
            start = i + 1
        i += 1
    out.append(text[start:])
    return [p.strip() for p in out if p.strip()]


def _paren_body(text: str) -> str | None:
    depth, quote, esc_backslash, start = 0, "", False, -1
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if quote:
            if esc_backslash and ch == "\\":
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and text[i + 1] == quote:
                    i += 2
                    continue
                quote = ""
                esc_backslash = False
            i += 1
            continue
        if ch in ("E", "e") and i + 1 < n and text[i + 1] == "'":
            quote = "'"
            esc_backslash = True
            i += 2
            continue
        if ch in "'\"`":
            quote = ch
            esc_backslash = False
        elif ch == "(":
            depth += 1
            if depth == 1:
                start = i
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i]
        i += 1
    return None


def _strip_paren_clauses(text: str) -> str:
    """Remove parenthesized expressions (e.g. CHECK (x IS NOT NULL)) before keyword scanning."""
    out: list[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def _parse_column(defn: str) -> ERColumn | None:
    m = _NAME_RE.match(defn)
    if not m:
        return None
    name = _ident(m.group("name"))
    rest = defn[m.end() :].strip()
    mt = _MULTI_WORD_TYPE_RE.match(rest) or _TYPE_RE.match(rest)
    col_type = re.sub(r"\s+", " ", _ident(mt.group("type"))) if mt else "unknown"
    if mt:
        rest = rest[mt.end() :]
    fk: str | None = None
    mr = _REF_RE.search(rest)
    if mr:
        fk = _ident(mr.group("tgt"))
    flat_upper = _strip_paren_clauses(rest).upper()
    is_pk = bool(re.search(r"\bPRIMARY\s+KEY\b", flat_upper))
    is_not_null = bool(re.search(r"\bNOT\s+NULL\b", flat_upper))
    is_unique = bool(re.search(r"\bUNIQUE\b", flat_upper))
    return ERColumn(
        name=name,
        col_type=col_type,
        pk=is_pk,
        fk=fk,
        nullable=(not is_not_null) and (not is_pk),
        unique=is_unique,
    )


def _parse_table(name_raw: str, body: str, warnings: list[str]) -> ERTable:
    name = _ident(name_raw)
    schema = ""
    if "." in name:
        schema, _, name = name.rpartition(".")
    cols: list[ERColumn] = []
    fks: list[tuple[str, str]] = []
    for defn in _scan_split(body, ","):
        if _TABLE_CONSTRAINT_SKIP_RE.match(defn):
            continue
        head = defn.split(None, 1)[0].upper()
        if head == "CONSTRAINT":
            m = _CONSTRAINT_RE.match(defn)
            if not m:
                warnings.append(f"unparsable constraint in {name}: {defn[:60]!r}")
                continue
            defn = defn[m.end() :]
            if _TABLE_CONSTRAINT_SKIP_RE.match(defn):
                continue
            head = defn.split(None, 1)[0].upper()
        if head == "PRIMARY":
            mm = re.search(r"\(([^)]*)\)", defn)
            for cname in mm.group(1).split(",") if mm else []:
                cname = _ident(cname.strip())
                if cname:
                    cols = [replace(c, pk=True, nullable=False) if c.name == cname else c for c in cols]
            continue
        if head == "UNIQUE":
            mm = re.search(r"\(([^)]*)\)", defn)
            for cname in mm.group(1).split(",") if mm else []:
                cname = _ident(cname.strip())
                if cname:
                    cols = [replace(c, unique=True) if c.name == cname else c for c in cols]
            continue
        if head == "FOREIGN":
            mf = re.match(r"FOREIGN\s+KEY\s*\(\s*([^\s)]+)\s*\)\s*", defn, re.I)
            mr = _REF_RE.search(defn) if mf else None
            if mf and mr:
                fks.append((_ident(mf.group(1)), _ident(mr.group("tgt"))))
            else:
                warnings.append(f"unparsable FK constraint in {name}: {defn[:60]!r}")
            continue
        col = _parse_column(defn)
        if col is None:
            warnings.append(f"unparsable column in {name}: {defn[:60]!r}")
            continue
        cols.append(col)

    for col_name, tgt_full in fks:
        if any(c.name == col_name for c in cols):
            cols = [replace(c, fk=tgt_full) if c.name == col_name else c for c in cols]
        else:
            warnings.append(f"table-level FK column {col_name!r} not found in {name}")
    return ERTable(name=name, columns=cols, schema=schema)


def parse_ddl(
    sql_text: str,
    *,
    warnings: list[str] | None = None,
) -> tuple[list[ERTable], list[tuple[str, str, str, str, str]]]:
    """Parse CREATE TABLE and ALTER TABLE FOREIGN KEY statements into ER tables and relations."""
    warn_list = warnings if warnings is not None else []
    tables: list[ERTable] = []
    by_full: dict[str, int] = {}
    by_bare: dict[str, list[int]] = {}
    alter_fks: list[tuple[str, str, str]] = []
    alter_pks: list[tuple[str, list[str]]] = []
    alter_uqs: list[tuple[str, list[str]]] = []

    for stmt in _scan_split(_strip_comments(sql_text), ";"):
        mc = _CREATE_RE.match(stmt)
        if mc:
            body = _paren_body(stmt)
            if body is None:
                warn_list.append(f"unbalanced parentheses in CREATE TABLE {mc.group('name')!r}")
                continue
            t = _parse_table(mc.group("name"), body, warn_list)
            full_key = f"{t.schema}.{t.name}" if t.schema else t.name
            if full_key in by_full:
                warn_list.append(f"duplicate table {full_key!r}: keeping the first definition")
                continue
            idx = len(tables)
            by_full[full_key] = idx
            by_bare.setdefault(t.name, []).append(idx)
            tables.append(t)
            continue
        ma = _ALTER_FK_RE.match(stmt)
        if ma:
            alter_fks.append((_ident(ma.group("src")), _ident(ma.group("col")), _ident(ma.group("tgt"))))
            continue
        mpk = _ALTER_PK_RE.match(stmt)
        if mpk:
            cols_list = [_ident(c.strip()) for c in mpk.group("cols").split(",") if c.strip()]
            alter_pks.append((_ident(mpk.group("src")), cols_list))
            continue
        muq = _ALTER_UQ_RE.match(stmt)
        if muq:
            cols_list = [_ident(c.strip()) for c in muq.group("cols").split(",") if c.strip()]
            alter_uqs.append((_ident(muq.group("src")), cols_list))

    def _lookup_idx(full: str, *, default_schema: str = "") -> int | None:
        if full in by_full:
            return by_full[full]
        if "." not in full and default_schema:
            qualified = f"{default_schema}.{full}"
            if qualified in by_full:
                return by_full[qualified]
        bare = full.rpartition(".")[2] if "." in full else full
        matches = by_bare.get(bare, [])
        if len(matches) == 1:
            return matches[0]
        return None

    def _tkey(tbl: ERTable) -> str:
        return f"{tbl.schema}.{tbl.name}" if tbl.schema else tbl.name

    for src_raw, pk_cols in alter_pks:
        s_idx = _lookup_idx(src_raw)
        if s_idx is None:
            warn_list.append(f"ALTER TABLE PK source {src_raw!r} unknown: skipped")
            continue
        src = tables[s_idx]
        pk_set = set(pk_cols)
        tables[s_idx] = replace(
            src,
            columns=[replace(c, pk=True, nullable=False) if c.name in pk_set else c for c in src.columns],
        )

    for src_raw, uq_cols in alter_uqs:
        s_idx = _lookup_idx(src_raw)
        if s_idx is None:
            warn_list.append(f"ALTER TABLE UNIQUE source {src_raw!r} unknown: skipped")
            continue
        src = tables[s_idx]
        uq_set = set(uq_cols)
        tables[s_idx] = replace(
            src,
            columns=[replace(c, unique=True) if c.name in uq_set else c for c in src.columns],
        )

    # Apply ALTER TABLE foreign keys back onto ERTable columns so FK badges render.
    for src_raw, col_name, tgt_full in alter_fks:
        s_idx = _lookup_idx(src_raw)
        if s_idx is None:
            warn_list.append(f"ALTER TABLE source {src_raw!r} unknown: skipped")
            continue
        src = tables[s_idx]
        if not any(c.name == col_name for c in src.columns):
            warn_list.append(f"ALTER TABLE {src_raw}.{col_name}: column not found: skipped")
            continue
        updated_cols = [replace(c, fk=tgt_full) if (c.name == col_name and not c.fk) else c for c in src.columns]
        tables[s_idx] = replace(src, columns=updated_cols)

    relations: list[tuple[str, str, str, str, str]] = []
    for t in tables:
        pk_count = sum(1 for c in t.columns if c.pk)
        src_key = _tkey(t)
        for col in t.columns:
            if not col.fk:
                continue
            t_idx = _lookup_idx(col.fk, default_schema=t.schema)
            if t_idx is None:
                warn_list.append(f"FK {src_key}.{col.name} -> unknown table {col.fk!r}: skipped")
                continue
            tgt = tables[t_idx]
            sole_pk = col.pk and pk_count == 1
            start = "0..1" if (col.unique or sole_pk) else "0..*"
            end = "1" if not col.nullable else "0..1"
            relations.append((src_key, _tkey(tgt), start, end, col.name))

    return tables, relations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate an editable draw.io ER diagram from SQL/PostgreSQL DDL.")
    parser.add_argument("sql_file", type=Path, help="Path to the .sql DDL file.")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output .drawio path.")
    parser.add_argument("--preset", default="pastel-technical", help="Built-in or custom preset name.")
    parser.add_argument("--title", default=None, help="Diagram title (default derived from filename).")
    parser.add_argument("--cols", type=int, default=3, help="Number of grid columns (default: 3).")
    parser.add_argument("--id-seed", default=None, help="Optional seed for deterministic native IDs.")
    parser.add_argument(
        "--preserve-ids",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Reuse IDs from existing output file.",
    )
    parser.add_argument("--strict-warnings", action="store_true", help="Treat parser and validator warnings as errors.")
    args = parser.parse_args(argv)

    try:
        sql_text = args.sql_file.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Error: cannot read {args.sql_file}: {exc}", file=sys.stderr)
        return 2

    parse_warnings: list[str] = []
    tables, relations = parse_ddl(sql_text, warnings=parse_warnings)
    for w in parse_warnings:
        print(f"Warning: {w}", file=sys.stderr)
    if not tables:
        print("Error: no CREATE TABLE statements found.", file=sys.stderr)
        return 2

    out = args.output if args.output is not None else args.sql_file.with_suffix(".drawio")
    title = args.title or args.sql_file.stem.replace("_", " ").replace("-", " ").strip().title()
    try:
        book = ERDiagram.build_from_tables(
            title,
            tables,
            relations,
            preset=args.preset,
            cols=args.cols,
            id_seed=args.id_seed,
        )
    except (KeyError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if args.preserve_ids and out.is_file():
        book.preserve_ids_from(out)
    book.write(out)
    print(f"Built: {out} ({len(tables)} tables, {len(relations)} relations)")

    issues = validate_drawio.validate_file(out, notation="er")
    for issue in issues:
        print(issue.format(), file=sys.stderr if issue.severity == "ERROR" else sys.stdout)
    bad = [i for i in issues if i.severity == "ERROR" or (args.strict_warnings and i.severity == "WARNING")]
    if bad or (args.strict_warnings and parse_warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
