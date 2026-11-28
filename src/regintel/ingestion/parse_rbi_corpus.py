"""Batch-parse RBI PDFs into per-document JSON files and a CSV manifest.

Example (run from the RegIntel project root):
    python src/regintel/ingestion/parse_rbi_corpus.py \
        --input-dir data/raw/rbi \
        --output-dir data/processed/rbi/json

The manifest defaults to data/processed/rbi/parsed_documents.csv when the
output directory is data/processed/rbi/json.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

try:
    from pdf_parser import parse_pdf, save_parsed_document
except ModuleNotFoundError:  # Also support importing this file as a package module.
    from .pdf_parser import parse_pdf, save_parsed_document


MANIFEST_FIELDS = [
    "document_id",
    "pdf_filename",
    "json_path",
    "rbi_identifiers",
    "department_reference_numbers",
    "document_date",
    "department",
    "document_title",
    "source_url",
    "total_pages",
    "parsing_status",
    "ocr_required",
    "ocr_pages",
    "body_reference_count",
    "warnings_count",
    "error",
]


def _join_values(items: list[dict[str, Any]], key: str = "normalized") -> str:
    values = [str(item.get(key, "")).strip() for item in items]
    return "; ".join(value for value in values if value)


def _manifest_row(
    pdf_path: Path,
    json_path: Path,
    manifest_dir: Path,
    parsed: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """Create a flat CSV row from a parsed document or a failed parse."""
    relative_json_path = Path(json_path).resolve().relative_to(
        manifest_dir.resolve()
    ).as_posix()

    if error is not None or parsed is None:
        return {
            "document_id": "",
            "pdf_filename": pdf_path.name,
            "json_path": relative_json_path,
            "rbi_identifiers": "",
            "department_reference_numbers": "",
            "document_date": "",
            "department": "",
            "document_title": "",
            "source_url": "",
            "total_pages": "",
            "parsing_status": "failed",
            "ocr_required": "",
            "ocr_pages": "",
            "body_reference_count": "",
            "warnings_count": "",
            "error": error or "Unknown parsing error",
        }

    metadata = parsed.get("document_metadata", {})
    parsing_info = parsed.get("parsing_info", {})
    pages = parsed.get("pages", [])
    ocr_pages = parsing_info.get("ocr_pages", [])

    page_warning_count = sum(len(page.get("warnings", [])) for page in pages)
    global_warning_count = len(parsing_info.get("warnings", []))

    document_date = metadata.get("document_date") or {}
    if isinstance(document_date, dict):
        document_date_value = document_date.get("normalized") or document_date.get("raw") or ""
    else:
        document_date_value = str(document_date)

    return {
        "document_id": metadata.get("document_id") or "",
        "pdf_filename": pdf_path.name,
        "json_path": relative_json_path,
        "rbi_identifiers": _join_values(metadata.get("rbi_identifiers", [])),
        "department_reference_numbers": _join_values(
            metadata.get("department_reference_numbers", [])
        ),
        "document_date": document_date_value,
        "department": metadata.get("department") or "",
        "document_title": metadata.get("document_title") or "",
        "source_url": metadata.get("source_url") or "",
        "total_pages": metadata.get("total_pages", len(pages)),
        "parsing_status": parsing_info.get("parsing_status", "success"),
        "ocr_required": bool(ocr_pages),
        "ocr_pages": "; ".join(str(page) for page in ocr_pages),
        "body_reference_count": len(parsed.get("body_references", [])),
        "warnings_count": page_warning_count + global_warning_count,
        "error": "",
    }


def write_manifest(rows: list[dict[str, Any]], manifest_path: Path) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def parse_directory(
    input_dir: Path,
    output_dir: Path,
    manifest_path: Path,
    recursive: bool = False,
) -> list[dict[str, Any]]:
    if not input_dir.exists() or not input_dir.is_dir():
        raise NotADirectoryError(f"Input directory does not exist: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_files = sorted(
        input_dir.rglob("*.pdf") if recursive else input_dir.glob("*.pdf")
    )

    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in: {input_dir}")

    rows: list[dict[str, Any]] = []
    total = len(pdf_files)

    print(f"Found {total} PDF files in: {input_dir}")
    print(f"JSON output directory: {output_dir}")
    print(f"CSV manifest: {manifest_path}\n")

    for index, pdf_path in enumerate(pdf_files, start=1):
        json_path = output_dir / f"{pdf_path.stem}.json"
        print(f"[{index}/{total}] {pdf_path.name}", end=" ... ")

        try:
            parsed = parse_pdf(pdf_path)
            save_parsed_document(parsed, json_path)
            row = _manifest_row(
                pdf_path, json_path, manifest_path.parent, parsed=parsed
            )
            print(
                f"OK | pages={row['total_pages']} | "
                f"OCR={row['ocr_required']} | "
                f"references={row['body_reference_count']}"
            )
        except Exception as exc:  # Keep processing the remaining corpus.
            row = _manifest_row(
                pdf_path,
                json_path,
                manifest_path.parent,
                error=f"{type(exc).__name__}: {exc}",
            )
            print(f"FAILED | {row['error']}")

        rows.append(row)
        # Write after every PDF so progress is not lost if the batch stops.
        write_manifest(rows, manifest_path)

    succeeded = sum(row["parsing_status"] != "failed" for row in rows)
    failed = total - succeeded
    ocr_count = sum(row["ocr_required"] is True for row in rows)

    print("\n========== BATCH COMPLETE ==========")
    print(f"Total PDFs: {total}")
    print(f"Parsed successfully: {succeeded}")
    print(f"Failed: {failed}")
    print(f"Documents with OCR-flagged pages: {ocr_count}")
    print(f"Manifest saved: {manifest_path}")

    return rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Parse RBI PDFs into per-document JSON and a CSV manifest."
    )
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="CSV output path (default: ../parsed_documents.csv beside JSON folder).",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Search for PDFs in subdirectories too.",
    )
    args = parser.parse_args()

    manifest_path = args.manifest or (args.output_dir.parent / "parsed_documents.csv")

    try:
        parse_directory(
            input_dir=args.input_dir,
            output_dir=args.output_dir,
            manifest_path=manifest_path,
            recursive=args.recursive,
        )
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
