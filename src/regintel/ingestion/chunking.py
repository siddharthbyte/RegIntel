import csv
import json
from pathlib import Path
from typing import Any


# ============================================================
# 1. CONFIGURATION
# ============================================================

SEPARATORS = [
    "\n\n",  # Paragraph boundary
    "\n",    # Line boundary
    ". ",    # Sentence boundary
    " ",     # Word boundary
    ""       # Character boundary (last resort)
]


# ============================================================
# 2. LOAD PARSED DOCUMENT
# ============================================================

def load_parsed_document(
    json_path: str | Path
) -> dict[str, Any]:
    """
    Load one parsed regulatory document from JSON.
    """

    json_path = Path(json_path)

    if not json_path.exists():
        raise FileNotFoundError(
            f"Parsed JSON file not found: {json_path}"
        )

    with json_path.open("r", encoding="utf-8") as file:
        parsed_document = json.load(file)

    return parsed_document


# ============================================================
# 3. EXTRACT PAGE TEXT
# ============================================================

def extract_pages(
    parsed_document: dict[str, Any]
) -> list[dict[str, Any]]:
    """
    Extract cleaned text and physical page numbers.
    """

    pages = parsed_document.get("pages", [])

    if not pages:
        raise ValueError("No pages found in parsed document.")

    page_records = []

    for page in pages:

        page_number = page.get("pdf_page_number")
        page_text = page.get("cleaned_text", "")

        if not page_text or not page_text.strip():
            continue

        page_records.append({
            "page_number": page_number,
            "text": page_text
        })

    return page_records


# ============================================================
# 4. EXTRACT DOCUMENT METADATA
# ============================================================

def extract_document_metadata(
    parsed_document: dict[str, Any]
) -> dict[str, Any]:
    """
    Extract document-level metadata.
    """

    metadata = parsed_document.get(
        "document_metadata", {}
    )

    if not isinstance(metadata, dict):
        metadata = {}

    document_date = metadata.get("document_date") or {}

    if not isinstance(document_date, dict):
        document_date = {}

    return {
        "document_id": metadata.get("document_id"),
        "issuer": metadata.get("issuer"),

        "circular_number": normalize_identifier_list(
            metadata.get("rbi_identifiers", [])
            ),

        "department_reference_number": normalize_identifier_list(
            metadata.get("department_reference_numbers", [])
            ),

        "publication_date": document_date.get(
            "normalized"
        ),

        "document_title": metadata.get(
            "document_title"
        ),

        "pdf_filename": metadata.get("pdf_filename")
    }


# ============================================================
# 5. SPLIT TEXT WHILE PRESERVING SEPARATORS
# ============================================================

def split_preserving_separator(
    text: str,
    separator: str
) -> list[str]:
    """
    Split text while retaining separators in the output.
    """

    if separator == "":
        return list(text)

    parts = text.split(separator)

    splits = []

    for index, part in enumerate(parts):

        # Attach separator to the preceding piece
        if index < len(parts) - 1:
            part += separator

        if part:
            splits.append(part)

    return splits


# ============================================================
# 6. RECURSIVELY CREATE SMALLER TEXT PIECES
# ============================================================

def recursive_pieces(
    text: str,
    chunk_size: int,
    separators: list[str]
) -> list[str]:
    """
    Recursively split oversized text using finer separators.

    Returns non-overlapping pieces in original text order.
    """

    # Base case
    if len(text) <= chunk_size:
        return [text]

    if not separators:
        return [
            text[i:i + chunk_size]
            for i in range(0, len(text), chunk_size)
        ]

    # Find the first usable separator
    separator_index = None

    for index, separator in enumerate(separators):

        if separator == "" or separator in text:
            separator_index = index
            break

    if separator_index is None:
        return [
            text[i:i + chunk_size]
            for i in range(0, len(text), chunk_size)
        ]

    separator = separators[separator_index]

    remaining_separators = separators[
        separator_index + 1:
    ]

    # Split while preserving original text
    splits = split_preserving_separator(
        text,
        separator
    )

    final_pieces = []

    for piece in splits:

        if len(piece) > chunk_size:

            sub_pieces = recursive_pieces(
                text=piece,
                chunk_size=chunk_size,
                separators=remaining_separators
            )

            final_pieces.extend(sub_pieces)

        else:
            final_pieces.append(piece)

    return final_pieces


# ============================================================
# 7. MERGE PIECES WITH OVERLAP
# ============================================================

def merge_text_pieces(
    pieces: list[str],
    chunk_size: int,
    chunk_overlap: int
) -> list[str]:
    """
    Merge smaller pieces into chunks.

    Overlap is applied exactly once between consecutive chunks.
    """

    chunks = []
    current_chunk = ""

    for piece in pieces:

        if len(piece) > chunk_size:
            raise ValueError(
                "A text piece exceeds the configured chunk size."
            )

        if not current_chunk:
            current_chunk = piece
            continue

        candidate = current_chunk + piece

        # Add piece if it fits
        if len(candidate) <= chunk_size:
            current_chunk = candidate

        else:

            # Save completed chunk
            chunks.append(current_chunk)

            # Retain suffix of previous chunk
            overlap = (
                current_chunk[-chunk_overlap:]
                if chunk_overlap > 0
                else ""
            )

            # Ensure overlap + next piece fits
            available_overlap = max(
                0,
                chunk_size - len(piece)
            )

            if len(overlap) > available_overlap:
                overlap = overlap[-available_overlap:] if available_overlap else ""

            # Start next chunk with overlap
            current_chunk = overlap + piece

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


# ============================================================
# 8. MAIN RECURSIVE CHUNKING FUNCTION
# ============================================================

def recursive_split(
    text: str,
    chunk_size: int = 500,
    chunk_overlap: int = 100,
    separators: list[str] | None = None
) -> list[str]:
    """
    Recursively split text and generate overlapping chunks.

    Chunk size and overlap are measured in characters,
    not words or tokens.
    """

    if chunk_size <= 0:
        raise ValueError(
            "chunk_size must be greater than zero."
        )

    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError(
            "chunk_overlap must be >= 0 and smaller than chunk_size."
        )

    if not text:
        return []

    if separators is None:
        separators = SEPARATORS

    # Stage 1: Create non-overlapping pieces
    pieces = recursive_pieces(
        text=text,
        chunk_size=chunk_size,
        separators=separators
    )

    # Stage 2: Merge pieces and apply overlap once
    chunks = merge_text_pieces(
        pieces=pieces,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    return chunks


# ============================================================
# 9. GENERATE METADATA-RICH CHUNKS
# ============================================================

def create_chunks(
    parsed_document: dict[str, Any],
    chunk_size: int = 500,
    chunk_overlap: int = 100
) -> list[dict[str, Any]]:
    """
    Generate chunks from all document pages.

    Each chunk retains document metadata and page information.
    """

    pages = extract_pages(parsed_document)

    metadata = extract_document_metadata(
        parsed_document
    )

    all_chunks = []

    global_chunk_index = 0

    for page in pages:

        page_chunks = recursive_split(
            text=page["text"],
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        for page_chunk_index, chunk_text in enumerate(page_chunks):

            chunk_record = {
                **metadata,

                "chunk_id": (
                    f"{metadata.get('document_id')}_"
                    f"{global_chunk_index}"
                ),

                "chunk_index": global_chunk_index,

                "page_number": page["page_number"],

                "page_chunk_index": page_chunk_index,

                "chunk_text": chunk_text,

                "chunk_char_count": len(chunk_text)
            }

            all_chunks.append(chunk_record)

            global_chunk_index += 1

    return all_chunks





def normalize_identifier_list(
    identifiers: Any
) -> list[str]:
    """
    Convert structured identifiers into normalized strings.
    """

    if not identifiers:
        return []

    if not isinstance(identifiers, list):
        identifiers = [identifiers]

    normalized = []

    for identifier in identifiers:

        if isinstance(identifier, dict):
            value = (
                identifier.get("normalized")
                or identifier.get("raw")
            )
        else:
            value = identifier

        if value:
            normalized.append(str(value).strip())

    return normalized

output_path = (
    r"D:\PROJECTS_PORTFOLIO\RegIntel\data\processed"
    r"\rbi\chunks\all_rbi_chunks.csv"
)

#save file as csv

import csv
import json
from pathlib import Path
from typing import Any

def export_chunks_to_csv(
    chunks: list[dict[str, Any]],
    output_path: str | Path
) -> None:

    if not chunks:
        raise ValueError("No chunks available to export.")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = list(chunks[0].keys())

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for chunk in chunks:

            row = chunk.copy()

            for key, value in row.items():

                if isinstance(value, (list, dict)):
                    row[key] = json.dumps(
                        value,
                        ensure_ascii=False
                    )

            writer.writerow(row)

    print(f"Successfully exported {len(chunks)} chunks.")
    print(f"Saved at: {output_path}")
