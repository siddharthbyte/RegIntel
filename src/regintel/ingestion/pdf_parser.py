"""Conservative PDF parser for the RegIntel RBI ingestion MVP.

The parser preserves raw page text, creates a cleaned page-level representation,
extracts primary document identifiers/date, records body references separately,
and flags pages that may require OCR. It never edits the source PDF.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF


PARSER_VERSION = "0.2.0"

# A page with no extractable text is flagged for OCR. The threshold is a review
# heuristic, not proof that a page is scanned.
MIN_EXTRACTED_CHARACTERS_FOR_OCR_REVIEW = 30

# Footer search is restricted to the lower part of a page. Position is only one
# signal; Hindi + institutional/contact signals are also required.
FOOTER_SEARCH_START_RATIO = 0.55
FOOTER_MAX_VERTICAL_GAP_RATIO = 0.04

RBI_IDENTIFIER_RE = re.compile(
    r"\bRBI\s*/\s*\d{4}-\d{2}\s*/\s*\d+\b", re.IGNORECASE
)

# Examples: DoR.AML.REC.261/14.06.001/2026-27 and
# DOR.STR.REC.44/21-04-048/2025-26.
DEPARTMENT_REFERENCE_RE = re.compile(
    r"\b[A-Z]{2,}(?:\.[A-Z]{2,}){1,5}\.\d+/[A-Z0-9./-]+\b",
    re.IGNORECASE,
)

DATE_RE = re.compile(
    r"\b(?:"
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2},?\s+\d{4}"
    r"|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{4}"
    r"|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}"
    r")\b",
    re.IGNORECASE,
)

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
CONTACT_RE = re.compile(
    r"\b(phone|telephone|tel\.?|fax|email|e-mail)\b"
    r"|फोन|टेलीफोन|फैक्स|फैक्?स|ई-मेल|टेल",
    re.IGNORECASE,
)
DEPARTMENT_RE = re.compile(r"\bdepartment\b|विभाग", re.IGNORECASE)
ADDRESS_RE = re.compile(
    r"\b(central office|central office building|mumbai|fort|shahid bhagat singh)\b"
    r"|केंद्रीय कार्यालय|मुंबई|मुम्बई",
    re.IGNORECASE,
)
FOOTER_EXTRA_RE = re.compile(
    r"\bcaution\b|never sends mails|हिंदी.*(?:प्रयोग|बढ़ाइए|बढ़ाइए)",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.\w+\b")


def _normalize_whitespace(text: str) -> str:
    """Normalize spacing while preserving paragraph boundaries."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\t\f\v ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _normalize_identifier(value: str) -> str:
    """Normalize whitespace around slashes without changing identifier content."""
    value = re.sub(r"\s*/\s*", "/", value.strip())
    value = re.sub(r"\s+", "", value)
    return value


def _normalize_date(raw_date: str) -> str | None:
    """Convert supported English date formats to ISO YYYY-MM-DD."""
    from datetime import datetime

    value = re.sub(r"\s+", " ", raw_date.strip().replace(",", ""))
    formats = (
        "%B %d %Y",
        "%d %B %Y",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%m-%y",
        "%d/%m/%y",
    )
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _extract_page_blocks(page: fitz.Page) -> list[dict[str, Any]]:
    """Extract non-empty text blocks and retain their geometry for analysis."""
    page_height = float(page.rect.height)
    blocks: list[dict[str, Any]] = []

    for block_index, block in enumerate(page.get_text("blocks", sort=True)):
        x0, y0, x1, y1, text, *_ = block
        text = text.strip()
        if not text:
            continue

        blocks.append(
            {
                "block_index": block_index,
                "text": text,
                "x0": round(float(x0), 2),
                "y0": round(float(y0), 2),
                "x1": round(float(x1), 2),
                "y1": round(float(y1), 2),
                "y_top_ratio": float(y0) / page_height if page_height else 0.0,
                "y_bottom_ratio": float(y1) / page_height if page_height else 0.0,
            }
        )
    return blocks


def _group_bottom_blocks(
    blocks: list[dict[str, Any]], page_height: float
) -> list[list[dict[str, Any]]]:
    candidates = [
        block
        for block in blocks
        if block["y_top_ratio"] >= FOOTER_SEARCH_START_RATIO
    ]
    candidates.sort(key=lambda item: item["y0"])

    max_gap = page_height * FOOTER_MAX_VERTICAL_GAP_RATIO
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []

    for block in candidates:
        if not current:
            current = [block]
            continue

        vertical_gap = block["y0"] - current[-1]["y1"]
        if vertical_gap <= max_gap:
            current.append(block)
        else:
            groups.append(current)
            current = [block]

    if current:
        groups.append(current)
    return groups




''' def detect_footer_groups(
    blocks: list[dict[str, Any]], page_height: float
) -> list[dict[str, Any]]:
    """Return conservative footer candidates; does not remove any text."""
    detected: list[dict[str, Any]] = []

    for group in _group_bottom_blocks(blocks, page_height):
        combined = " ".join(item["text"] for item in group)
        has_hindi = bool(DEVANAGARI_RE.search(combined))
        has_contact = bool(CONTACT_RE.search(combined)) or bool(EMAIL_RE.search(combined))
        has_department = bool(DEPARTMENT_RE.search(combined))
        has_address = bool(ADDRESS_RE.search(combined))
        has_extra = bool(FOOTER_EXTRA_RE.search(combined))

        score = (
            2 * has_hindi
            + 2 * has_contact
            + 2 * has_department
            + 1 * has_address
            + 1 * has_extra
        )

        # Conservative: require Hindi plus contact information, or Hindi plus
        # both department and address signals. The score is an audit signal.
        is_candidate = has_hindi and (
            has_contact or (has_department and has_address)
        ) and score >= 4

        if is_candidate:
            detected.append(
                {
                    "block_indices": [item["block_index"] for item in group],
                    "block_texts": [item["text"] for item in group],
                    "text": combined,
                    "score": int(score),
                    "signals": {
                            "hindi": has_hindi,
                            "contact": has_contact,
                            "department": has_department,
                            "address": has_address,
                            "institutional_extra": has_extra,
                            },
                }
            )
    return detected  '''



def detect_footer_groups(
    blocks: list[dict[str, Any]], page_height: float
) -> list[dict[str, Any]]:
    """Identify footer blocks without removing nearby body/table content."""

    detected: list[dict[str, Any]] = []

    for group in _group_bottom_blocks(blocks, page_height):

        combined = " ".join(item["text"] for item in group)

        # First, check whether the overall group resembles a footer.
        has_hindi = bool(DEVANAGARI_RE.search(combined))
        has_contact = bool(CONTACT_RE.search(combined)) or bool(
            EMAIL_RE.search(combined)
        )
        has_department = bool(DEPARTMENT_RE.search(combined))
        has_address = bool(ADDRESS_RE.search(combined))

        group_is_footer_candidate = has_hindi and (
            has_contact or (has_department and has_address)
        )

        if not group_is_footer_candidate:
            continue

        # Now identify individual footer blocks within that group.
        footer_blocks = []

        for block in group:
            block_text = block["text"]

            block_hindi = bool(DEVANAGARI_RE.search(block_text))
            block_contact = bool(CONTACT_RE.search(block_text)) or bool(
                EMAIL_RE.search(block_text)
            )
            block_department = bool(DEPARTMENT_RE.search(block_text))
            block_address = bool(ADDRESS_RE.search(block_text))
            block_extra = bool(FOOTER_EXTRA_RE.search(block_text))

            is_footer_block = (
                (block_hindi and (
                    block_contact or block_address or block_extra
                ))
                or (block_department and block_address)
            )

            if is_footer_block:
                footer_blocks.append(block)

        if not footer_blocks:
            continue

        detected.append({
            "block_indices": [
                item["block_index"] for item in footer_blocks
            ],
            "block_texts": [
                item["text"] for item in footer_blocks
            ],
            "text": " ".join(
                item["text"] for item in footer_blocks
            ),
            "score": 1,
            "signals": {
                "hindi": has_hindi,
                "contact": has_contact,
                "department": has_department,
                "address": has_address,
            },
        })

    return detected



def _trim_first_page_before_rbi_identifier(
    text: str,
) -> tuple[str, str | None]:
    """
    Remove everything before the first RBI identifier.
    If no RBI identifier is found, preserve the original text.
    """
    match = RBI_IDENTIFIER_RE.search(text)

    if not match:
        return text, None

    removed_prefix = text[:match.start()]
    cleaned_text = text[match.start():]

    return cleaned_text, removed_prefix if removed_prefix.strip() else None



def _extract_primary_metadata(
    first_page_text: str, source_metadata: dict[str, Any] | None = None
) -> dict[str, Any]:
    source_metadata = source_metadata or {}

    rbi_matches = RBI_IDENTIFIER_RE.findall(first_page_text)
    department_matches = DEPARTMENT_REFERENCE_RE.findall(first_page_text)

    # The first date found close to the primary reference number is treated as
    # the document issue date. We avoid taking dates from later body paragraphs.
    date_raw: str | None = None
    first_page_lines = first_page_text.splitlines()
    reference_line_indices = [
        i
        for i, line in enumerate(first_page_lines)
        if RBI_IDENTIFIER_RE.search(line) or DEPARTMENT_REFERENCE_RE.search(line)
    ]
    for line_index in reference_line_indices:
        nearby_lines = first_page_lines[max(0, line_index - 1): line_index + 3]
        for line in nearby_lines:
            match = DATE_RE.search(line)
            if match:
                date_raw = match.group(0)
                break
        if date_raw:
            break

    if date_raw is None:
        # Some PDFs put the reference and date in separate adjacent text blocks.
        # This fallback is deliberately limited to the top 25% of page 1 text.
        top_text = "\n".join(first_page_lines[:18])
        match = DATE_RE.search(top_text)
        if match:
            date_raw = match.group(0)

    document_id = source_metadata.get("document_id")
    if not document_id:
        primary_identifier = rbi_matches[0] if rbi_matches else None
        if primary_identifier:
            document_id = re.sub(r"[^a-zA-Z0-9]+", "_", primary_identifier).strip("_").lower()
        else:
            document_id = None

    return {
        "document_id": document_id,
        "issuer": source_metadata.get("issuer", "Reserve Bank of India"),
        "rbi_identifiers": [
            {
                "raw": value,
                "normalized": _normalize_identifier(value),
                "source_page": 1,
                "source": "pdf",
            }
            for value in dict.fromkeys(rbi_matches)
        ],
        "department_reference_numbers": [
            {
                "raw": value,
                "normalized": _normalize_identifier(value),
                "source_page": 1,
                "source": "pdf",
            }
            for value in dict.fromkeys(department_matches)
        ],
        "document_date": {
            "raw": date_raw,
            "normalized": _normalize_date(date_raw) if date_raw else None,
            "source_page": 1 if date_raw else None,
            "source": "pdf" if date_raw else None,
        },
        "department": source_metadata.get("department"),
        "document_title": source_metadata.get("document_title"),
        "source_url": source_metadata.get("source_url"),
        "pdf_filename": source_metadata.get("pdf_filename"),
        "total_pages": None,
        "metadata_conflicts": [],
    }

"""
def _remove_footer_blocks(
    text: str,
    footer_groups: list[dict[str, Any]],
) -> tuple[str, list[str], list[str]]:
    
    Remove detected footer blocks from page text.

    Returns:
        cleaned_text
        removed_footer_text
        unmatched_footer_text
    
    cleaned_text = text
    removed_footer_text: list[str] = []
    unmatched_footer_text: list[str] = []

    for group in footer_groups:
        for block_text in group.get("block_texts", []):

            if not block_text.strip():
                continue

            # Match the block while allowing different whitespace
            # and line-break arrangements.
            tokens = re.split(r"\s+", block_text.strip())
            pattern = r"\s+".join(
                re.escape(token) for token in tokens
            )

            matches = list(re.finditer(pattern, cleaned_text))

            if not matches:
                unmatched_footer_text.append(block_text)
                continue

            # Remove the last matching occurrence to reduce
            # the chance of removing an earlier body-text mention.
            match = matches[-1]

            cleaned_text = (
                cleaned_text[:match.start()]
                + cleaned_text[match.end():]
            )

            removed_footer_text.append(block_text)

    cleaned_text = _normalize_whitespace(cleaned_text)

    return cleaned_text, removed_footer_text, unmatched_footer_text


"""

def build_cleaned_text_from_blocks(
    blocks: list[dict[str, Any]],
    footer_groups: list[dict[str, Any]],
) -> tuple[str, list[str]]:

    # Collect the indices of blocks identified as footer content.
    footer_indices = {
        index
        for group in footer_groups
        for index in group["block_indices"]
    }

    removed_footer_text = []
    remaining_blocks = []

    for block in blocks:

        if block["block_index"] in footer_indices:
            removed_footer_text.append(block["text"])
        else:
            remaining_blocks.append(block["text"])

    # Reconstruct the page using only the remaining blocks.
    cleaned_text = "\n".join(remaining_blocks)

    cleaned_text = _normalize_whitespace(cleaned_text)

    return cleaned_text, removed_footer_text

def _remove_footer_blocks(
    text: str,
    footer_groups: list[dict[str, Any]],
) -> tuple[str, list[str], list[str]]:

    removed_footer_text: list[str] = []
    unmatched_footer_text: list[str] = []

    for group in footer_groups:

        for block_text in group.get("block_texts", []):

            if not block_text.strip():
                continue

            # Normalize whitespace for comparison.
            normalized_block = re.sub(
                r"\s+", " ", block_text
            ).strip()

            normalized_text = re.sub(
                r"\s+", " ", text
            )

            # Escape extracted text before building regex.
            tokens = normalized_block.split()

            pattern = r"\s+".join(
                re.escape(token) for token in tokens
            )

            matches = list(
                re.finditer(pattern, text, re.IGNORECASE)
            )

            if matches:
                match = matches[-1]

                text = (
                    text[:match.start()]
                    + text[match.end():]
                )

                removed_footer_text.append(block_text)

            else:
                unmatched_footer_text.append(block_text)

    text = _normalize_whitespace(text)

    return text, removed_footer_text, unmatched_footer_text


def _extract_body_references(pages: list[dict[str, Any]], metadata: dict[str, Any]) -> list[dict[str, Any]]:
    primary_rbi = {
        item["normalized"] for item in metadata["rbi_identifiers"]
    }
    primary_department = {
        item["normalized"] for item in metadata["department_reference_numbers"]
    }

    references: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()

    for page in pages:
        text = page["raw_text"]
        patterns = (
            ("rbi_identifier", RBI_IDENTIFIER_RE),
            ("department_reference_number", DEPARTMENT_REFERENCE_RE),
        )
        for reference_type, pattern in patterns:
            for match in pattern.finditer(text):
                raw = match.group(0)
                normalized = _normalize_identifier(raw)
                if normalized in primary_rbi or normalized in primary_department:
                    continue
                key = (normalized, page["pdf_page_number"])
                if key in seen:
                    continue
                seen.add(key)
                start = max(0, match.start() - 180)
                end = min(len(text), match.end() + 180)
                references.append(
                    {
                        "reference_text": raw,
                        "normalized": normalized,
                        "reference_type": reference_type,
                        "pdf_page_number": page["pdf_page_number"],
                        "context": _normalize_whitespace(text[start:end]),
                        "relationship": "unknown",
                        "relationship_extraction_method": None,
                    }
                )
    return references


def parse_pdf(
    pdf_path: str | Path,
    source_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse one PDF into the RegIntel intermediate JSON schema."""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    pages_output: list[dict[str, Any]] = []
    ocr_pages: list[int] = []
    pages_flagged_for_review: list[int] = []
    global_warnings: list[str] = []

    with fitz.open(pdf_path) as document:
        if document.is_encrypted:
            raise ValueError(f"Encrypted PDF cannot be parsed: {pdf_path.name}")

        total_pages = len(document)
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            
            
            raw_text = page.get_text("text", sort=True)

            blocks = _extract_page_blocks(page)

            footer_groups = detect_footer_groups(
                blocks,
                float(page.rect.height)
            )   

            cleaned_text, removed_footer_text = (
                build_cleaned_text_from_blocks(
                     blocks,
                    footer_groups
    )
)


# -----------------------------------------
# STEP 1: Remove first-page prefix
# -----------------------------------------

            removed_prefix_text = None

            if page_number == 1:
                cleaned_text, removed_prefix_text = (
                _trim_first_page_before_rbi_identifier(
                cleaned_text
                )
            )

# -----------------------------------------
# STEP 2: Remove detected footer blocks
# -----------------------------------------

            unmatched_footer_text = []

            footer_detected = bool(footer_groups)

# OCR assessment uses original extracted text,
# not the cleaned text.
            char_count = len(raw_text)


            char_count = len(cleaned_text)
            ocr_required = char_count < MIN_EXTRACTED_CHARACTERS_FOR_OCR_REVIEW
            if ocr_required:
                ocr_pages.append(page_number)
                pages_flagged_for_review.append(page_number)

            
            page_warnings: list[str] = []

            if footer_detected and unmatched_footer_text:
                page_warnings.append(
                    "Some detected footer blocks could not be matched "
                    "in extracted page text."
                )

            if page_number == 1 and not RBI_IDENTIFIER_RE.search(raw_text):
                page_warnings.append(
                    "RBI identifier not found on first page; "
                    "preliminary text was preserved."
    )

            if ocr_required:
                page_warnings.append(
                    "Very little extractable text; review for OCR requirement."
    )


            pages_output.append(
                {
                    "pdf_page_number": page_number,
                    "raw_text": raw_text,
                    "cleaned_text": cleaned_text,
                    "raw_char_count": len(raw_text),
                    "cleaned_char_count": len(cleaned_text),
                    "extraction_method": "pymupdf",
                    "ocr_required": ocr_required,
                    "footer_detected": footer_detected,
                    "footer_candidates": footer_groups,
                    "removed_footer_text": removed_footer_text,
                    "removed_prefix_text": removed_prefix_text or "",

                    "footer_removal_failures": unmatched_footer_text,
                    "warnings": page_warnings,
                }
            )

    metadata = _extract_primary_metadata(
        pages_output[0]["raw_text"] if pages_output else "",
        source_metadata=source_metadata,
    )
    metadata["pdf_filename"] = pdf_path.name
    metadata["total_pages"] = len(pages_output)

    body_references = _extract_body_references(pages_output, metadata)

    if not pages_output:
        global_warnings.append("PDF contains no pages.")

    return {
        "schema_version": "1.0",
        "document_metadata": metadata,
        "pages": pages_output,
        "body_references": body_references,
        "parsing_info": {
            "parser_version": PARSER_VERSION,
            "extraction_library": "PyMuPDF",
            "parsing_status": "success",
            "pages_processed": len(pages_output),
            "ocr_pages": ocr_pages,
            "pages_flagged_for_review": pages_flagged_for_review,
            "warnings": global_warnings,
        },
    }


def save_parsed_document(parsed_document: dict[str, Any], output_path: str | Path) -> Path:
    """Save one parsed document as UTF-8 JSON."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(parsed_document, file, ensure_ascii=False, indent=2)
    return output_path


def parse_and_save(
    pdf_path: str | Path,
    output_dir: str | Path,
    source_metadata: dict[str, Any] | None = None,
) -> Path:
    """Convenience wrapper: parse a PDF and save its JSON representation."""
    pdf_path = Path(pdf_path)
    parsed = parse_pdf(pdf_path, source_metadata=source_metadata)
    output_path = Path(output_dir) / f"{pdf_path.stem}.json"
    return save_parsed_document(parsed, output_path)
