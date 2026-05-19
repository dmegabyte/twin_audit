#!/usr/bin/env python3
"""Read-only Google Sheets advisory helper for Twin24 audits."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import parse_qs, unquote, urlparse
from urllib.request import Request, urlopen


GOOGLE_SHEETS_HOST = "docs.google.com"
GOOGLE_SCRIPTS_HOST = "script.google.com"
GOOGLE_SHEETS_URL_RE = re.compile(r'https?://docs\.google\.com/spreadsheets/d/[^"\'<>\s]+')
GOOGLE_SCRIPT_URL_RE = re.compile(r'https?://script\.google\.com/macros/s/[^"\'<>\s]+')
SPREADSHEET_URL_PARAM_RE = re.compile(r'spreadsheet_url=([^&\s]+)')
HEADER_SCAN_LIMIT = 10
HEADER_TOKEN_RE = re.compile(r"[^0-9a-zа-яё]+", re.IGNORECASE)

COLUMN_ALIASES: dict[str, list[str]] = {
    "shop_type": ["тип выдачи", "вид выдачи", "shop type"],
    "order_delivery": ["тип доставки", "delivery", "delivery type", "order delivery"],
    "delivery": ["тип доставки", "order_delivery", "delivery type", "order delivery"],
    "order_cancel_reason": ["причина отмены", "причины отмены", "reason for cancellation"],
}


@dataclass(frozen=True)
class SpreadsheetReference:
    raw: str
    source_kind: str
    spreadsheet_id: str | None = None
    gid: str | None = None
    worksheet_name: str | None = None
    export_url: str | None = None
    proxy_url: str | None = None


@dataclass
class SheetTable:
    reference: SpreadsheetReference
    headers: list[str]
    rows: list[list[str]]
    header_row_index: int = 0
    recovered: bool = False
    recovery_notes: list[str] = field(default_factory=list)


@dataclass
class ComparisonResult:
    column: str
    expected: list[str]
    actual: list[str]
    missing: list[str]
    extra: list[str]
    status: str
    notes: list[str]


def dedupe_preserve_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def normalize_value(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return value.replace("\r\n", "\n").strip()


def normalize_header_token(value: Any) -> str:
    token = normalize_value(value).casefold()
    token = HEADER_TOKEN_RE.sub(" ", token)
    return " ".join(token.split())


def normalize_expected(values: Iterable[str]) -> list[str]:
    normalized: list[str] = []
    for value in values:
        for part in str(value).split(","):
            part = normalize_value(part)
            if part:
                normalized.append(part)
    return dedupe_preserve_order(normalized)


def same_header(left: Any, right: Any) -> bool:
    return normalize_header_token(left) == normalize_header_token(right)


def alias_groups_for(column: str) -> list[list[str]]:
    target = normalize_header_token(column)
    groups: list[list[str]] = []

    canonical_group = [column]
    for canonical, aliases in COLUMN_ALIASES.items():
        members = [canonical, *aliases]
        if any(normalize_header_token(member) == target for member in members):
            canonical_group.extend(members)
    if canonical_group:
        groups.append(dedupe_preserve_order(canonical_group))
    return groups


def header_aliases() -> set[str]:
    aliases: set[str] = set()
    for canonical, values in COLUMN_ALIASES.items():
        aliases.add(normalize_header_token(canonical))
        for value in values:
            aliases.add(normalize_header_token(value))
    return aliases


def split_spreadsheet_id(path: str) -> str | None:
    parts = [part for part in path.split("/") if part]
    try:
        index = parts.index("d")
        return parts[index + 1]
    except (ValueError, IndexError):
        return None


def parse_gid(raw: str | None, query: dict[str, list[str]], fragment: str) -> str | None:
    if raw:
        return raw
    if "gid" in query and query["gid"]:
        return query["gid"][0]
    if fragment.startswith("gid="):
        return fragment.split("=", 1)[1]
    return None


def build_export_url(spreadsheet_id: str, gid: str | None) -> str:
    gid_value = gid or "0"
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=csv&gid={gid_value}"


def normalize_source(source: str, *, gid: str | None = None, worksheet_name: str | None = None) -> SpreadsheetReference:
    candidate = normalize_value(source)
    parsed = urlparse(candidate)

    if parsed.scheme in {"http", "https"}:
        query = parse_qs(parsed.query)
        fragment_query = parse_qs(parsed.fragment)
        fragment_gid = fragment_query.get("gid", [None])[0] if fragment_query else None
        resolved_gid = parse_gid(gid, query, parsed.fragment)
        resolved_worksheet_name = (
            worksheet_name
            or query.get("worksheet_name", [None])[0]
            or fragment_query.get("worksheet_name", [None])[0]
        )

        if parsed.netloc.endswith(GOOGLE_SHEETS_HOST) and "/spreadsheets/d/" in parsed.path:
            spreadsheet_id = split_spreadsheet_id(parsed.path)
            export_url = build_export_url(spreadsheet_id, resolved_gid) if spreadsheet_id else None
            return SpreadsheetReference(
                raw=candidate,
                source_kind="google_sheets_url",
                spreadsheet_id=spreadsheet_id,
                gid=resolved_gid or fragment_gid,
                worksheet_name=resolved_worksheet_name,
                export_url=export_url,
            )

        if parsed.netloc.endswith(GOOGLE_SCRIPTS_HOST):
            spreadsheet_id = query.get("spreadsheetId", [None])[0]
            return SpreadsheetReference(
                raw=candidate,
                source_kind="apps_script_url",
                spreadsheet_id=spreadsheet_id,
                gid=resolved_gid,
                worksheet_name=resolved_worksheet_name,
                proxy_url=candidate,
            )

        if parsed.path.endswith(".csv") or query.get("output", [None])[0] == "csv":
            return SpreadsheetReference(
                raw=candidate,
                source_kind="csv_url",
                worksheet_name=resolved_worksheet_name,
                proxy_url=candidate,
            )

        return SpreadsheetReference(
            raw=candidate,
            source_kind="url",
            worksheet_name=resolved_worksheet_name,
            proxy_url=candidate,
        )

    path = Path(candidate)
    if path.exists():
        return SpreadsheetReference(
            raw=str(path),
            source_kind="file",
            worksheet_name=worksheet_name or path.stem,
            proxy_url=str(path.resolve()),
        )

    if re.fullmatch(r"[A-Za-z0-9_-]{20,}", candidate):
        export_url = build_export_url(candidate, gid)
        return SpreadsheetReference(
            raw=candidate,
            source_kind="spreadsheet_id",
            spreadsheet_id=candidate,
            gid=gid,
            worksheet_name=worksheet_name,
            export_url=export_url,
        )

    return SpreadsheetReference(
        raw=candidate,
        source_kind="text",
        worksheet_name=worksheet_name,
        proxy_url=candidate,
    )


def fetch_text(url: str, *, timeout: int = 30) -> str:
    request = Request(url, headers={"User-Agent": "Twin24-GoogleSheets-Advisor/1.0"})
    with urlopen(request, timeout=timeout) as response:  # nosec - advisory helper only
        body = response.read()
        charset = response.headers.get_content_charset() or "utf-8"
    return body.decode(charset, errors="replace")


def read_reference_text(reference: SpreadsheetReference) -> str:
    if reference.source_kind == "file":
        return Path(reference.proxy_url or reference.raw).read_text(encoding="utf-8")
    if reference.export_url:
        return fetch_text(reference.export_url)
    if reference.proxy_url and reference.proxy_url.startswith("http"):
        return fetch_text(reference.proxy_url)
    raise ValueError(f"Unable to read source: {reference.raw}")


def sniff_dialect(sample: str) -> csv.Dialect:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        return csv.get_dialect("excel")


def score_header_row(row: list[str]) -> float:
    cells = [normalize_value(cell) for cell in row if normalize_value(cell)]
    if not cells:
        return -10_000.0

    normalized_cells = [normalize_header_token(cell) for cell in cells]
    alias_set = header_aliases()
    alias_hits = sum(1 for cell in normalized_cells if cell in alias_set)
    text_like = sum(1 for cell in cells if re.search(r"[A-Za-zА-Яа-яЁё]", cell))
    short_cells = sum(1 for cell in cells if len(cell) <= 48)
    numeric_like = sum(1 for cell in cells if re.fullmatch(r"[\d\s:./-]+", cell))
    unique_ratio = len(set(normalized_cells)) / max(len(normalized_cells), 1)

    return alias_hits * 20 + text_like * 2 + short_cells + unique_ratio * 3 - numeric_like * 4


def detect_header_row(rows: list[list[str]]) -> tuple[int, bool, list[str]]:
    if not rows:
        return 0, False, ["sheet is empty"]

    scan_limit = min(len(rows), HEADER_SCAN_LIMIT)
    scored_rows: list[tuple[float, int]] = []
    for index in range(scan_limit):
        scored_rows.append((score_header_row(rows[index]), index))

    best_score, best_index = max(scored_rows, key=lambda item: (item[0], -item[1]))
    first_score = scored_rows[0][0]
    recovered = best_index != 0 and best_score >= first_score + 3
    notes: list[str] = []

    if recovered:
        notes.append(f"header row recovered from row {best_index + 1}")
        notes.append(f"row {best_index + 1} scored higher than row 1")
    elif not rows[0]:
        notes.append("first row is empty, using the first non-empty row as headers")
        recovered = best_index != 0
    elif best_index == 0:
        notes.append("header row found in the first row")
    else:
        notes.append("first row kept as headers; recovery was not strong enough to override it")

    return (best_index if recovered else 0), recovered, notes


def parse_table(text: str, reference: SpreadsheetReference) -> SheetTable:
    cleaned = text.lstrip("\ufeff")
    sample = cleaned[:4096]
    dialect = sniff_dialect(sample)
    reader = csv.reader(io.StringIO(cleaned), dialect)
    rows = [[normalize_value(cell) for cell in row] for row in reader]
    if not rows:
        return SheetTable(reference=reference, headers=[], rows=[], header_row_index=0, recovered=False, recovery_notes=["sheet is empty"])

    header_row_index, recovered, recovery_notes = detect_header_row(rows)
    headers = rows[header_row_index]
    body = rows[header_row_index + 1 :]
    return SheetTable(
        reference=reference,
        headers=headers,
        rows=body,
        header_row_index=header_row_index,
        recovered=recovered,
        recovery_notes=recovery_notes,
    )


def load_table(source: str, *, gid: str | None = None, worksheet_name: str | None = None) -> SheetTable:
    reference = normalize_source(source, gid=gid, worksheet_name=worksheet_name)
    text = read_reference_text(reference)
    return parse_table(text, reference)


def column_index(headers: list[str], column: str, *, recover: bool = True) -> tuple[int | None, bool, list[str]]:
    normalized = normalize_header_token(column)
    for index, header in enumerate(headers):
        if normalize_header_token(header) == normalized:
            return index, False, []
    for index, header in enumerate(headers):
        if header.casefold() == normalize_value(column).casefold():
            return index, False, []
    if recover:
        aliases = alias_groups_for(column)[0]
        for alias in aliases:
            alias_token = normalize_header_token(alias)
            for index, header in enumerate(headers):
                if normalize_header_token(header) == alias_token:
                    return index, True, [f"column '{column}' recovered via alias '{alias}'"]
    return None, False, []


def column_values(table: SheetTable, column: str, *, recover: bool = True) -> tuple[list[str], list[str]]:
    index, recovered, notes = column_index(table.headers, column, recover=recover)
    if index is None:
        raise KeyError(column)
    values: list[str] = []
    for row in table.rows:
        if index < len(row):
            value = normalize_value(row[index])
            if value:
                values.append(value)
    return dedupe_preserve_order(values), notes if recovered else []


def compare_expected_to_actual(expected: list[str], actual: list[str], *, column: str) -> ComparisonResult:
    expected_order = dedupe_preserve_order(normalize_expected(expected))
    actual_order = dedupe_preserve_order(normalize_expected(actual))
    expected_set = set(expected_order)
    actual_set = set(actual_order)

    missing = [value for value in expected_order if value not in actual_set]
    extra = [value for value in actual_order if value not in expected_set]
    notes: list[str] = [
        "Скрипт читает таблицу как подсказчик, а не как источник истины.",
    ]
    if not missing and not extra:
        status = "match"
        notes.append("Набор значений совпадает с ожидаемым.")
    elif extra and not missing:
        status = "stale"
        notes.append("В таблице есть дополнительные значения, которых нет в ожидаемой схеме.")
    else:
        status = "mismatch"
        if missing:
            notes.append("В таблице не хватает ожидаемых значений.")
        if extra:
            notes.append("В таблице есть значения, которых нет в ожидаемом наборе.")

    return ComparisonResult(
        column=column,
        expected=expected_order,
        actual=actual_order,
        missing=missing,
        extra=extra,
        status=status,
        notes=notes,
    )


def load_workflow_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_sheet_links_from_workflow(text: str) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []

    for match in GOOGLE_SHEETS_URL_RE.finditer(text):
        url = match.group(0)
        reference = normalize_source(url)
        hits.append(
            {
                "kind": "google_sheets_url",
                "url": url,
                "reference": asdict(reference),
            }
        )

    for match in SPREADSHEET_URL_PARAM_RE.finditer(text):
        raw_value = unquote(match.group(1))
        if raw_value.startswith("http"):
            reference = normalize_source(raw_value)
            hits.append(
                {
                    "kind": "spreadsheet_url_param",
                    "url": raw_value,
                    "reference": asdict(reference),
                }
            )

    for match in GOOGLE_SCRIPT_URL_RE.finditer(text):
        url = match.group(0)
        reference = normalize_source(url)
        hits.append(
            {
                "kind": "apps_script_url",
                "url": url,
                "reference": asdict(reference),
            }
        )

    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str | None, str | None]] = set()
    for hit in hits:
        reference = hit["reference"]
        key = (hit["kind"], hit["url"], reference.get("spreadsheet_id"), reference.get("gid"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(hit)
    return unique


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="google-sheets-advisor",
        description="Read-only helper that inspects Google Sheets references, recovers shifted headers, and flags disagreements.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect = subparsers.add_parser("inspect", help="Inspect a sheet source, recover shifted headers, and list its columns")
    inspect.add_argument("source", help="Google Sheets URL, spreadsheet id, local CSV file, or CSV URL")
    inspect.add_argument("--gid", help="Worksheet gid override")
    inspect.add_argument("--worksheet-name", help="Worksheet name override for display")
    inspect.add_argument("--column", help="Show unique values for a specific column")
    inspect.add_argument("--limit", type=int, default=5, help="Maximum number of sample rows to print")
    inspect.add_argument("--output", choices=("text", "json"), default="text", help="Output format")

    compare = subparsers.add_parser("compare", help="Compare a sheet column against an expected value set, with header recovery")
    compare.add_argument("source", help="Google Sheets URL, spreadsheet id, local CSV file, or CSV URL")
    compare.add_argument("--column", required=True, help="Column to compare")
    compare.add_argument("--expected", nargs="+", required=True, help="Expected values, separated by spaces or commas")
    compare.add_argument("--gid", help="Worksheet gid override")
    compare.add_argument("--worksheet-name", help="Worksheet name override for display")
    compare.add_argument("--output", choices=("text", "json"), default="text", help="Output format")

    scan = subparsers.add_parser("scan", help="Scan a workflow export for Google Sheets-related references")
    scan.add_argument("workflow", help="Path to a Twin24 workflow JSON export")
    scan.add_argument("--output", choices=("text", "json"), default="text", help="Output format")

    return parser


def inspect_command(args: argparse.Namespace) -> int:
    try:
        table = load_table(args.source, gid=args.gid, worksheet_name=args.worksheet_name)
    except Exception as exc:  # noqa: BLE001
        payload = {"status": "unknown", "error": str(exc)}
        if args.output == "json":
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print("status: unknown")
            print(f"error: {exc}")
        return 1

    payload: dict[str, Any] = {
        "status": "ok",
        "reference": asdict(table.reference),
        "row_count": len(table.rows),
        "headers": table.headers,
        "format": {
            "header_row_index": table.header_row_index,
            "recovered": table.recovered,
            "notes": table.recovery_notes,
        },
    }

    if args.column:
        try:
            payload["column"] = args.column
            values, notes = column_values(table, args.column)
            payload["values"] = values
            if notes:
                payload.setdefault("recovery", {})["notes"] = notes
        except KeyError:
            payload["status"] = "unknown"
            payload["error"] = f"column not found: {args.column}"
            if args.output == "json":
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print("status: unknown")
                print(f"error: column not found: {args.column}")
            return 1
    else:
        payload["sample_rows"] = table.rows[: max(args.limit, 0)]

    if args.output == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print("Spreadsheet advisory inspect")
    print("- status: ok")
    print(f"- source kind: {table.reference.source_kind}")
    if table.reference.spreadsheet_id:
        print(f"- spreadsheet id: {table.reference.spreadsheet_id}")
    if table.reference.gid:
        print(f"- gid: {table.reference.gid}")
    if table.reference.worksheet_name:
        print(f"- worksheet name: {table.reference.worksheet_name}")
    print(f"- rows: {len(table.rows)}")
    print(f"- columns: {', '.join(table.headers) if table.headers else '(none)'}")
    if table.recovered:
        print(f"- format recovery: yes (header row {table.header_row_index + 1})")
    else:
        print("- format recovery: no")
    for note in table.recovery_notes:
        print(f"- note: {note}")
    if args.column:
        values = payload.get("values", [])
        print(f"- column: {args.column}")
        print(f"- values: {', '.join(values) if values else '(none)'}")
        recovery = payload.get("recovery", {})
        for note in recovery.get("notes", []):
            print(f"- note: {note}")
    else:
        print("- sample rows:")
        for index, row in enumerate(payload.get("sample_rows", []), start=1):
            print(f"  {index}. {row}")
    print("- note: this helper is advisory only; treat mismatches as signals to verify the docs.")
    return 0


def compare_command(args: argparse.Namespace) -> int:
    try:
        table = load_table(args.source, gid=args.gid, worksheet_name=args.worksheet_name)
        actual, recovery_notes = column_values(table, args.column)
    except Exception as exc:  # noqa: BLE001
        payload = {"status": "unknown", "error": str(exc)}
        if args.output == "json":
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print("status: unknown")
            print(f"error: {exc}")
        return 1

    expected = normalize_expected(args.expected)
    result = compare_expected_to_actual(expected, actual, column=args.column)
    payload = {
        "status": result.status,
        "reference": asdict(table.reference),
        "comparison": asdict(result),
        "format": {
            "header_row_index": table.header_row_index,
            "recovered": table.recovered,
            "notes": table.recovery_notes,
        },
    }
    if recovery_notes:
        payload["recovery"] = {"notes": recovery_notes}

    if args.output == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if result.status == "match" else 1

    print("Spreadsheet advisory compare")
    print(f"- status: {result.status}")
    print(f"- column: {result.column}")
    print(f"- expected: {', '.join(result.expected) if result.expected else '(none)'}")
    print(f"- actual: {', '.join(result.actual) if result.actual else '(none)'}")
    if table.recovered:
        print(f"- format recovery: yes (header row {table.header_row_index + 1})")
    else:
        print("- format recovery: no")
    for note in table.recovery_notes:
        print(f"- note: {note}")
    if result.missing:
        print(f"- missing: {', '.join(result.missing)}")
    if result.extra:
        print(f"- extra: {', '.join(result.extra)}")
    for note in recovery_notes:
        print(f"- note: {note}")
    for note in result.notes:
        print(f"- note: {note}")
    return 0 if result.status == "match" else 1


def scan_command(args: argparse.Namespace) -> int:
    workflow_path = Path(args.workflow)
    try:
        text = load_workflow_text(workflow_path)
    except Exception as exc:  # noqa: BLE001
        payload = {"status": "unknown", "error": str(exc)}
        if args.output == "json":
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print("status: unknown")
            print(f"error: {exc}")
        return 1

    hits = extract_sheet_links_from_workflow(text)
    payload = {
        "status": "ok",
        "workflow": str(workflow_path),
        "count": len(hits),
        "hits": hits,
        "note": "This scanner is advisory only; it highlights sheet references that may need manual verification.",
    }

    if args.output == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print("Workflow sheet scan")
    print(f"- workflow: {workflow_path}")
    print(f"- references: {len(hits)}")
    for index, hit in enumerate(hits, start=1):
        reference = hit["reference"]
        print(f"  {index}. {hit['kind']}")
        print(f"     url: {hit['url']}")
        if reference.get("spreadsheet_id"):
            print(f"     spreadsheet id: {reference['spreadsheet_id']}")
        if reference.get("gid"):
            print(f"     gid: {reference['gid']}")
        if reference.get("worksheet_name"):
            print(f"     worksheet name: {reference['worksheet_name']}")
    print("- note: this helper does not claim the docs are current; it only flags what needs checking.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "inspect":
        return inspect_command(args)
    if args.command == "compare":
        return compare_command(args)
    if args.command == "scan":
        return scan_command(args)
    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
