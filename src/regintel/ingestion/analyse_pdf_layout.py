
import fitz
import re
import csv
import random

from pathlib import Path
from collections import defaultdict, Counter


# ==========================================
# CONFIGURATION
# ==========================================

PDF_DIR = Path(r"D:\PROJECTS_PORTFOLIO\RegIntel\data\raw\rbi")

OUTPUT_DIR = Path(
    r"D:\PROJECTS_PORTFOLIO\RegIntel\data\analysis\header_footer_test"
)

SAMPLE_SIZE = 10
RANDOM_SEED = 42

# Page regions to investigate
HEADER_THRESHOLD = 0.15
FOOTER_THRESHOLD = 0.80


# ==========================================
# TEXT NORMALIZATION FOR COMPARISON
# ==========================================

def normalize_for_comparison(text):

    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)

    return text


# ==========================================
# IDENTIFY SPECIAL TEXT PATTERNS
# ==========================================

RBI_PATTERN = re.compile(
    r"\bRBI/\d{4}-\d{2}/\d+\b",
    re.IGNORECASE
)

PAGE_NUMBER_PATTERN = re.compile(r"^\d{1,4}$")


# ==========================================
# ANALYZE ONE PDF
# ==========================================

def analyze_pdf(pdf_path):

    doc = fitz.open(pdf_path)

    document_pages = []
    block_frequency = defaultdict(set)

    for page_index, page in enumerate(doc):

        page_number = page_index + 1

        page_width = page.rect.width
        page_height = page.rect.height

        blocks = page.get_text("blocks", sort=True)

        page_blocks = []

        for block_index, block in enumerate(blocks):

            x0, y0, x1, y1, text, block_no, block_type = block

            # Ignore image blocks and empty text blocks
            if block_type != 0 or not text.strip():
                continue

            clean_text = text.strip()

            normalized_text = normalize_for_comparison(clean_text)

            # Relative vertical position
            y_top = y0 / page_height
            y_bottom = y1 / page_height

            # Detect page number
            is_page_number = bool(
                PAGE_NUMBER_PATTERN.fullmatch(clean_text)
            )

            # Detect RBI circular identifier
            has_rbi_identifier = bool(
                RBI_PATTERN.search(clean_text)
            )

            # Identify possible header/footer regions
            is_top_region = y_top <= HEADER_THRESHOLD
            is_bottom_region = y_bottom >= FOOTER_THRESHOLD

            # Preserve first-page document identifiers
            if page_number == 1 and has_rbi_identifier:
                classification = "DOCUMENT_METADATA"

            elif is_page_number:
                classification = "POSSIBLE_PAGE_NUMBER"

            elif is_top_region:
                classification = "POSSIBLE_HEADER"

            elif is_bottom_region:
                classification = "POSSIBLE_FOOTER"

            else:
                classification = "BODY_CONTENT"

            block_data = {
                "pdf_name": pdf_path.name,
                "page_number": page_number,
                "block_index": block_index,
                "text": clean_text,
                "x0": round(x0, 2),
                "y0": round(y0, 2),
                "x1": round(x1, 2),
                "y1": round(y1, 2),
                "page_width": round(page_width, 2),
                "page_height": round(page_height, 2),
                "y_top_percent": round(y_top * 100, 2),
                "y_bottom_percent": round(y_bottom * 100, 2),
                "classification": classification,
                "has_rbi_identifier": has_rbi_identifier,
                "is_page_number": is_page_number,
                "normalized_text": normalized_text
            }

            page_blocks.append(block_data)

            # Track text occurrence across pages
            if not is_page_number:
                block_frequency[normalized_text].add(page_number)

        document_pages.append({
            "page_number": page_number,
            "total_pages": len(doc),
            "blocks": page_blocks
        })

    # ======================================
    # IDENTIFY REPEATED TEXT ACROSS PAGES
    # ======================================

    repeated_text = {
        text
        for text, pages in block_frequency.items()
        if len(pages) >= 2
    }

    # ======================================
    # FINAL BLOCK REPORT
    # ======================================

    all_block_records = []
    page_records = []

    for page_data in document_pages:

        page_number = page_data["page_number"]
        page_blocks = page_data["blocks"]

        page_classifications = Counter(
            block["classification"]
            for block in page_blocks
        )

        rbi_ids = [
            block["text"]
            for block in page_blocks
            if block["has_rbi_identifier"]
        ]

        repeated_blocks = []

        for block in page_blocks:

            is_repeated = (
                block["normalized_text"] in repeated_text
            )

            record = block.copy()

            record["repeated_across_pages"] = is_repeated

            if is_repeated:
                repeated_blocks.append(block["text"])

            all_block_records.append(record)

        page_records.append({
            "pdf_name": pdf_path.name,
            "page_number": page_number,
            "total_pages": page_data["total_pages"],
            "total_text_blocks": len(page_blocks),
            "possible_headers": page_classifications[
                "POSSIBLE_HEADER"
            ],
            "possible_footers": page_classifications[
                "POSSIBLE_FOOTER"
            ],
            "page_numbers_detected": page_classifications[
                "POSSIBLE_PAGE_NUMBER"
            ],
            "document_metadata_blocks": page_classifications[
                "DOCUMENT_METADATA"
            ],
            "repeated_blocks": " || ".join(repeated_blocks),
            "rbi_identifiers": " || ".join(rbi_ids)
        })

    doc.close()

    return all_block_records, page_records


# ==========================================
# MAIN EXECUTION
# ==========================================

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_files = list(PDF_DIR.glob("*.pdf"))

    if len(pdf_files) < SAMPLE_SIZE:
        raise ValueError(
            f"Only {len(pdf_files)} PDFs found. "
            f"Need at least {SAMPLE_SIZE}."
        )

    # Reproducible random sampling
    random.seed(RANDOM_SEED)

    selected_pdfs = random.sample(
        pdf_files,
        SAMPLE_SIZE
    )

    print(f"Total PDFs available: {len(pdf_files)}")
    print(f"Random PDFs selected: {len(selected_pdfs)}")

    all_blocks = []
    all_pages = []

    # Save selected PDF names
    with open(
        OUTPUT_DIR / "selected_pdfs.txt",
        "w",
        encoding="utf-8"
    ) as f:

        for pdf in selected_pdfs:
            f.write(pdf.name + "\n")

    # Process selected PDFs
    for index, pdf_path in enumerate(selected_pdfs, start=1):

        print(
            f"\n[{index}/{SAMPLE_SIZE}] "
            f"Analyzing: {pdf_path.name}"
        )

        try:

            blocks, pages = analyze_pdf(pdf_path)

            all_blocks.extend(blocks)
            all_pages.extend(pages)

            print(f"Pages analyzed: {len(pages)}")
            print(f"Text blocks extracted: {len(blocks)}")

        except Exception as e:

            print(f"ERROR: {pdf_path.name}: {e}")

    # Export block analysis
    if all_blocks:

        block_fields = list(all_blocks[0].keys())

        with open(
            OUTPUT_DIR / "block_analysis.csv",
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as f:

            writer = csv.DictWriter(
                f,
                fieldnames=block_fields
            )

            writer.writeheader()
            writer.writerows(all_blocks)

    # Export page summary
    if all_pages:

        page_fields = list(all_pages[0].keys())

        with open(
            OUTPUT_DIR / "page_summary.csv",
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as f:

            writer = csv.DictWriter(
                f,
                fieldnames=page_fields
            )

            writer.writeheader()
            writer.writerows(all_pages)

    print("\n========== ANALYSIS COMPLETE ==========")
    print(f"Reports saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
