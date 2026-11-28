
import fitz
import re
import csv
import random

from pathlib import Path
from collections import defaultdict, Counter


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PDF_DIR = Path(
    r"D:\PROJECTS_PORTFOLIO\RegIntel\data\raw\rbi"
)

OUTPUT_DIR = Path(
    r"D:\PROJECTS_PORTFOLIO\RegIntel\data\analysis\header_footer_test"
)

SAMPLE_SIZE = 15
RANDOM_SEED = 45

# Exploratory thresholds, not deletion rules
TOP_THRESHOLD = 0.15
BOTTOM_SEARCH_START = 0.55

# Maximum vertical gap for grouping nearby blocks
GROUP_GAP_RATIO = 0.04


# --------------------------------------------------
# PATTERNS
# --------------------------------------------------

# RBI circular number
RBI_PATTERN = re.compile(
    r"\bRBI/\d{4}-\d{2}/\d+\b",
    re.IGNORECASE
)

# Other RBI reference numbers, e.g.
# DOR.STR.REC.44/21-04-048/2025-26
# DOR.CRE.REC.380/07-02-008/2025-26
DEPARTMENT_REF_PATTERN = re.compile(
    r"\b[A-Z]{2,}(?:\.[A-Z]{2,}){1,4}\."
    r"\d+/\d{2}-\d{2}-\d{3}/\d{4}-\d{2}\b",
    re.IGNORECASE
)

DATE_PATTERN = re.compile(
    r"\b(?:"
    r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}"
    r"|"
    r"(?:January|February|March|April|May|June|July|"
    r"August|September|October|November|December)"
    r"\s+\d{1,2},?\s+\d{4}"
    r")\b",
    re.IGNORECASE
)

PAGE_NUMBER_PATTERN = re.compile(r"^\d{1,4}$")

DEVANAGARI_PATTERN = re.compile(r"[\u0900-\u097F]")

CONTACT_PATTERN = re.compile(
    r"\b(phone|telephone|tel\.?|fax|email|e-mail)\b"
    r"|फोन|टेलीफोन|फैक्स|ई-मेल|टेल",
    re.IGNORECASE
)

DEPARTMENT_PATTERN = re.compile(
    r"\bdepartment\b|विभाग",
    re.IGNORECASE
)

ADDRESS_PATTERN = re.compile(
    r"\b(central office|central office building|"
    r"mumbai|fort|shahid bhagat singh)\b"
    r"|केंद्रीय कार्यालय|मुंबई|मुम्बई",
    re.IGNORECASE
)

INSTITUTIONAL_EXTRA_PATTERN = re.compile(
    r"\bcaution\b|never sends mails|"
    r"हिंदी.*(प्रयोग|बढ़ाइए|बढ़ाइए)",
    re.IGNORECASE
)


# --------------------------------------------------
# TEXT UTILITIES
# --------------------------------------------------

def normalize_text(text):
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def contains_hindi(text):
    return bool(DEVANAGARI_PATTERN.search(text))


def is_document_reference(text):
    return bool(
        RBI_PATTERN.search(text)
        or DEPARTMENT_REF_PATTERN.search(text)
    )


# --------------------------------------------------
# GROUP NEARBY BLOCKS
# --------------------------------------------------

def group_nearby_blocks(blocks, page_height):

    bottom_blocks = [
        block for block in blocks
        if block["y_top"] >= BOTTOM_SEARCH_START
    ]

    bottom_blocks.sort(key=lambda x: x["y0"])

    groups = []
    current_group = []

    max_gap = page_height * GROUP_GAP_RATIO

    for block in bottom_blocks:

        if not current_group:
            current_group.append(block)
            continue

        previous_block = current_group[-1]

        vertical_gap = block["y0"] - previous_block["y1"]

        if vertical_gap <= max_gap:
            current_group.append(block)
        else:
            groups.append(current_group)
            current_group = [block]

    if current_group:
        groups.append(current_group)

    return groups


# --------------------------------------------------
# FOOTER DETECTION
# --------------------------------------------------

def detect_footer_groups(blocks, page_height):

    groups = group_nearby_blocks(blocks, page_height)

    footer_block_indices = set()
    footer_group_records = []

    for group_index, group in enumerate(groups):

        combined_text = " ".join(
            block["text"] for block in group
        )

        has_hindi = contains_hindi(combined_text)
        has_contact = bool(CONTACT_PATTERN.search(combined_text))
        has_department = bool(
            DEPARTMENT_PATTERN.search(combined_text)
        )
        has_address = bool(
            ADDRESS_PATTERN.search(combined_text)
        )
        has_extra = bool(
            INSTITUTIONAL_EXTRA_PATTERN.search(combined_text)
        )
        has_email = bool(
            re.search(r"\b[\w.+-]+@[\w.-]+\.\w+\b", combined_text)
        )

        # Scoring is used for inspection, not automatic deletion.
        score = sum([
            has_hindi * 2,
            has_contact * 2,
            has_department * 2,
            has_address * 1,
            has_extra * 1,
            has_email * 1
        ])

        # Conservative candidate rule:
        # Hindi must be present, along with contact information
        # or a department + address combination.
        is_candidate = (
            has_hindi
            and (
                has_contact
                or (has_department and has_address)
            )
            and score >= 4
        )

        if is_candidate:

            indices = [
                block["block_index"] for block in group
            ]

            footer_block_indices.update(indices)

            footer_group_records.append({
                "group_index": group_index,
                "block_indices": ", ".join(map(str, indices)),
                "score": score,
                "has_hindi": has_hindi,
                "has_contact": has_contact,
                "has_department": has_department,
                "has_address": has_address,
                "has_extra": has_extra,
                "has_email": has_email,
                "combined_text": combined_text
            })

    return footer_block_indices, footer_group_records


# --------------------------------------------------
# PDF ANALYSIS
# --------------------------------------------------

def analyze_pdf(pdf_path):

    doc = fitz.open(pdf_path)

    document_pages = []
    all_blocks = []
    all_footer_groups = []

    for page_index, page in enumerate(doc):

        page_number = page_index + 1

        page_width = page.rect.width
        page_height = page.rect.height

        raw_blocks = page.get_text("blocks", sort=True)

        page_blocks = []

        for block_index, block in enumerate(raw_blocks):

            x0, y0, x1, y1, text, block_no, block_type = block

            if block_type != 0 or not text.strip():
                continue

            clean_text = text.strip()

            page_blocks.append({
                "pdf_name": pdf_path.name,
                "page_number": page_number,
                "block_index": block_index,
                "text": clean_text,
                "normalized_text": normalize_text(clean_text),
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "y_top": y0 / page_height,
                "y_bottom": y1 / page_height,
                "page_width": page_width,
                "page_height": page_height
            })

        # Detect footer groups independently on every page.
        footer_indices, footer_groups = detect_footer_groups(
            page_blocks,
            page_height
        )

        for group in footer_groups:
            group["pdf_name"] = pdf_path.name
            group["page_number"] = page_number
            all_footer_groups.append(group)

        # Find document reference blocks.
        reference_blocks = [
            block for block in page_blocks
            if is_document_reference(block["text"])
        ]

        page_has_reference = bool(reference_blocks)

        for block in page_blocks:

            text = block["text"]

            is_page_number = bool(
                PAGE_NUMBER_PATTERN.fullmatch(text)
            )

            has_reference = is_document_reference(text)
            has_date = bool(DATE_PATTERN.search(text))

            # A date can be metadata when it is close to
            # a document reference block on the same page.
            near_reference = any(
                abs(block["y0"] - ref["y0"]) <= page_height * 0.06
                for ref in reference_blocks
            )

            if has_reference:
                classification = "DOCUMENT_METADATA"

            elif has_date and near_reference:
                classification = "DOCUMENT_METADATA_DATE"

            elif block["block_index"] in footer_indices:
                classification = "POSSIBLE_FOOTER"

            elif is_page_number:
                classification = "POSSIBLE_PAGE_NUMBER"

            else:
                classification = "BODY_CONTENT"

            block["classification"] = classification
            block["has_document_reference"] = has_reference
            block["has_date"] = has_date
            block["contains_hindi"] = contains_hindi(text)

            all_blocks.append(block)

        document_pages.append({
            "pdf_name": pdf_path.name,
            "page_number": page_number,
            "total_pages": len(doc),
            "total_text_blocks": len(page_blocks),
            "document_reference_found": page_has_reference,
            "possible_footer_blocks": len(footer_indices),
            "possible_footer_groups": len(footer_groups),
            "metadata_blocks": sum(
                b["classification"] == "DOCUMENT_METADATA"
                for b in page_blocks
            ),
            "metadata_date_blocks": sum(
                b["classification"] == "DOCUMENT_METADATA_DATE"
                for b in page_blocks
            ),
            "page_number_blocks": sum(
                b["classification"] == "POSSIBLE_PAGE_NUMBER"
                for b in page_blocks
            )
        })

    doc.close()

    return all_blocks, document_pages, all_footer_groups


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_files = list(PDF_DIR.glob("*.pdf"))

    if len(pdf_files) < SAMPLE_SIZE:
        raise ValueError(
            f"Only {len(pdf_files)} PDFs found. "
            f"Need at least {SAMPLE_SIZE}."
        )

    random.seed(RANDOM_SEED)

    selected_pdfs = random.sample(
        pdf_files,
        SAMPLE_SIZE
    )

    all_blocks = []
    all_pages = []
    all_footer_groups = []

    with open(
        OUTPUT_DIR / "selected_pdfs.txt",
        "w",
        encoding="utf-8"
    ) as file:

        for pdf in selected_pdfs:
            file.write(pdf.name + "\n")

    print(f"Total PDFs available: {len(pdf_files)}")
    print(f"Random PDFs selected: {len(selected_pdfs)}")

    for index, pdf_path in enumerate(selected_pdfs, start=1):

        print(
            f"\n[{index}/{SAMPLE_SIZE}] "
            f"Analyzing: {pdf_path.name}"
        )

        try:

            blocks, pages, footer_groups = analyze_pdf(pdf_path)

            all_blocks.extend(blocks)
            all_pages.extend(pages)
            all_footer_groups.extend(footer_groups)

            print(f"Pages analyzed: {len(pages)}")
            print(f"Text blocks: {len(blocks)}")
            print(f"Possible footer groups: {len(footer_groups)}")

        except Exception as error:
            print(f"ERROR: {pdf_path.name}: {error}")

    # Export block analysis
    if all_blocks:

        with open(
            OUTPUT_DIR / "block_analysis.csv",
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(all_blocks[0].keys())
            )

            writer.writeheader()
            writer.writerows(all_blocks)

    # Export page summary
    if all_pages:

        with open(
            OUTPUT_DIR / "page_summary.csv",
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(all_pages[0].keys())
            )

            writer.writeheader()
            writer.writerows(all_pages)

    # Export suspected footer groups
    if all_footer_groups:

        with open(
            OUTPUT_DIR / "footer_groups.csv",
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(all_footer_groups[0].keys())
            )

            writer.writeheader()
            writer.writerows(all_footer_groups)

    print("\n========== ANALYSIS COMPLETE ==========")
    print(f"Reports saved to: {OUTPUT_DIR}")
    print("1. selected_pdfs.txt")
    print("2. block_analysis.csv")
    print("3. page_summary.csv")
    print("4. footer_groups.csv")


if __name__ == "__main__":
    main()
