import requests
import re
import csv
import time
import hashlib
import json

from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup






import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BASE_URL = "https://www.rbi.org.in"
INDEX_URL = f"{BASE_URL}/Scripts/BS_CircularIndexDisplay.aspx"

session = requests.Session()

headers = {
    "User-Agent": "Mozilla/5.0",
    "Referer": INDEX_URL,
}

# STEP 1: Initial GET request
response = session.get(
    INDEX_URL,
    headers=headers,
    timeout=30
)

response.raise_for_status()

soup = BeautifulSoup(response.text, "html.parser")

form = soup.find("form", id="form1")

if form is None:
    raise ValueError("RBI form not found")

# STEP 2: Extract current form fields
#it collects form data so that it can potentially be sent back to the website in another HTTP request.
payload = {}

for field in form.find_all("input"):

    name = field.get("name")

    if not name:
        continue

    field_type = field.get("type", "").lower()

    if field_type in ["checkbox", "radio"]:
        if not field.has_attr("checked"):
            continue

    payload[name] = field.get("value", "")

print(payload)

# STEP 3: Select 2026 - All Months
payload["hdnYear"] = "2026"
payload["hdnMonth"] = "0"

print("Submitting archive request...")
print("Year:", payload["hdnYear"])
print("Month:", payload["hdnMonth"])

# STEP 4: Submit ASP.NET form
form_action = urljoin(INDEX_URL, form.get("action", ""))

post_response = session.post(
    form_action,
    data=payload,
    headers=headers,
    timeout=30
)

post_response.raise_for_status()

# STEP 5: Inspect returned HTML
result_soup = BeautifulSoup(
    post_response.text,
    "html.parser"
)

import re
import csv
from urllib.parse import urljoin
from pathlib import Path

# --------------------------------------------------
# 1. Locate the actual circular table
# --------------------------------------------------

circular_table = None

for table in result_soup.find_all("table"):
    headers = [
        cell.get_text(" ", strip=True).lower()
        for cell in table.find_all("tr")[0].find_all(["th", "td"])
    ]

    if "circular number" in headers:
        circular_table = table
        break

if circular_table is None:
    raise ValueError("Circular listing table not found")

# --------------------------------------------------
# 2. Extract circular metadata
# --------------------------------------------------

records = []

for row in circular_table.find_all("tr")[1:]:

    cells = row.find_all("td")

    # Ignore malformed or non-data rows
    if len(cells) != 5:
        continue

    identifier_cell = cells[0]

    identifier_text = identifier_cell.get_text(" ", strip=True)

    # Extract circular number
    circular_match = re.search(
    r"RBI/(?:[A-Za-z]+/)?\d{4}-\d{2,4}/\d+",
    identifier_text,
    re.IGNORECASE
)

    circular_number = (
        circular_match.group(0)
        if circular_match
        else None
    )

    # Preserve the remaining identifier/reference text
    reference_number = identifier_text

    if circular_match:
        reference_number = (
            identifier_text.replace(circular_number, "", 1).strip()
        )

    # Extract detail page URL
    anchor = identifier_cell.find("a", href=True)

    detail_url = (
        urljoin(INDEX_URL, anchor["href"])
        if anchor
        else None
    )

    record = {
        "circular_number": circular_number,
        "reference_number": reference_number,
        "identifier_text": identifier_text,
        "date_of_issue": cells[1].get_text(" ", strip=True),
        "department": cells[2].get_text(" ", strip=True),
        "subject": cells[3].get_text(" ", strip=True),
        "meant_for": cells[4].get_text(" ", strip=True),
        "detail_url": detail_url,
        "source": "RBI",
        "archive_year": 2026
    }

    records.append(record)

# Identify records where circular number wasn't extracted

unmatched_records = [
    record for record in records
    if not record["circular_number"]
]

print("\n========== UNMATCHED IDENTIFIERS ==========")
print("Total unmatched:", len(unmatched_records))

for record in unmatched_records:
    print("\nIdentifier:", record["identifier_text"])
    print("Date:", record["date_of_issue"])
    print("Subject:", record["subject"])
    print("URL:", record["detail_url"])

# --------------------------------------------------
# 3. Basic validation
# --------------------------------------------------

print("\n========== CATALOGUE SUMMARY ==========")

print("Total records:", len(records))
print(
    "Records with circular number:",
    sum(bool(r["circular_number"]) for r in records)
)
print(
    "Records with detail URL:",
    sum(bool(r["detail_url"]) for r in records)
)

print(
    "Unique detail URLs:",
    len(set(r["detail_url"] for r in records if r["detail_url"]))
)

print("\nFirst 3 records:")

for record in records[:3]:
    print(record)

print("\nLast 3 records:")

for record in records[-3:]:
    print(record)

# --------------------------------------------------
# 4. Save catalogue
# --------------------------------------------------

output_dir = Path("data") / "metadata"
output_dir.mkdir(parents=True, exist_ok=True)

csv_path = output_dir / "rbi_circulars_2026.csv"

fieldnames = list(records[0].keys())

with open(csv_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(records)

print("\nCatalogue saved:", csv_path.resolve())


# Test individual RBI circular detail page
'''
detail_url = "https://www.rbi.org.in/Scripts/BS_CircularIndexDisplay.aspx?Id=13758"

detail_headers = {
    "User-Agent": "Mozilla/5.0",
    "Referer": INDEX_URL,
}

response = session.get(
    detail_url,
    headers=detail_headers,
    timeout=30
)

response.raise_for_status()

detail_soup = BeautifulSoup(response.text, "html.parser")

print("Status:", response.status_code)
print("Page title:", detail_soup.title.get_text(strip=True))

'''

# Test PDF extraction on 3 different circulars

test_records = records[:3]
detail_headers = {
    "User-Agent": "Mozilla/5.0",
    "Referer": INDEX_URL,
}

for record in test_records:

    print("\n" + "=" * 60)
    print("Circular:", record["circular_number"])
    print("Subject:", record["subject"])

    response = session.get(
        record["detail_url"],
        headers=detail_headers,
        timeout=30
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    attachments = []

    for link in soup.find_all(
        "a",
        id=re.compile(r"^APDF_", re.I)
    ):

        parent = link.find_parent("td")

        size_element = (
            parent.find(id=re.compile(r"^SPDF_", re.I))
            if parent else None
        )

        attachments.append({
            "pdf_url": urljoin(
                record["detail_url"],
                link.get("href", "")
            ),
            "file_size": (
                size_element.get_text(" ", strip=True)
                if size_element else None
            ),
            "attachment_id": link.get("id")
        })

    print("Attachments found:", len(attachments))

    for attachment in attachments:
        print(attachment)




'''

# Find all links that might point to documents
print("\n========== DOCUMENT LINKS ==========")


# Extract actual RBI circular PDF attachments

pdf_attachments = []

for link in detail_soup.find_all("a", id=re.compile(r"^APDF_", re.I)):

    pdf_url = urljoin(detail_url, link.get("href", ""))

    # Extract associated PDF size from parent cell
    parent = link.find_parent("td")
    file_size = None

    if parent:
        size_element = parent.find(
            id=re.compile(r"^SPDF_", re.I)
        )

        if size_element:
            file_size = size_element.get_text(" ", strip=True)

    pdf_attachments.append({
        "pdf_url": pdf_url,
        "file_size": file_size,
        "attachment_id": link.get("id")
    })

print("\n========== RBI PDF ATTACHMENTS ==========")

for attachment in pdf_attachments:
    print(attachment)


# Inspect the first PDF link and its parent elements

for link in detail_soup.find_all("a", href=True):
    href = link["href"]

    if ".pdf" in href.lower() and "rbidocs.rbi.org.in" in href.lower():
        print("\n========== PDF LINK HTML ==========")
        print(link.prettify())

        print("\n========== PARENT HTML ==========")
        print(link.parent.prettify())

        break
        
'''

'''

import hashlib

# -----------------------------------------
# Download one RBI circular PDF
# -----------------------------------------

# Select the first circular
record = records[0]

# Fetch its detail page
response = session.get(
    record["detail_url"],
    headers=detail_headers,
    timeout=30
)
response.raise_for_status()

detail_soup = BeautifulSoup(response.text, "html.parser")

# Find the actual RBI PDF attachment
pdf_link = detail_soup.find(
    "a",
    id=re.compile(r"^APDF_", re.I)
)

if pdf_link is None:
    raise ValueError("No PDF attachment found")

pdf_url = urljoin(
    record["detail_url"],
    pdf_link["href"]
)

# Create destination directory
output_dir = Path("data/raw/rbi")
output_dir.mkdir(parents=True, exist_ok=True)

# Create a stable local filename
safe_name = record["circular_number"].replace("/", "_")
pdf_path = output_dir / f"{safe_name}.pdf"

# Download PDF
import time

pdf_headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/pdf,*/*",
    "Referer": detail_url,
    "Connection": "close"
}

pdf_response = None

for attempt in range(3):
    try:
        print(f"Downloading PDF... Attempt {attempt + 1}/3")

        pdf_response = requests.get(
            pdf_url,
            headers=pdf_headers,
            timeout=(15, 90)
        )

        pdf_response.raise_for_status()
        break

    except requests.exceptions.RequestException as e:
        print("Download attempt failed:", e)

        if attempt == 2:
            raise

        time.sleep(3)

if not pdf_response.content.startswith(b"%PDF-"):
    raise ValueError("Downloaded response is not a valid PDF")
pdf_response.raise_for_status()

# Validate PDF content
if not pdf_response.content.startswith(b"%PDF-"):
    raise ValueError("Downloaded file is not a valid PDF")

# Save PDF
pdf_path.write_bytes(pdf_response.content)

# Calculate SHA-256 hash
sha256_hash = hashlib.sha256(
    pdf_response.content
).hexdigest()

# Display results
print("\n========== DOWNLOAD RESULT ==========")
print("Circular:", record["circular_number"])
print("PDF URL:", pdf_url)
print("Saved at:", pdf_path.resolve())
print("File size:", len(pdf_response.content), "bytes")
print("SHA-256:", sha256_hash)
print("Download status: SUCCESS")
'''



# =====================================================
# BULK RBI PDF DOWNLOADER
# =====================================================

# Output directory
output_dir = Path("data/raw/rbi")
output_dir.mkdir(parents=True, exist_ok=True)

# Metadata CSV
csv_path = Path("data/metadata/rbi_circulars_2026.csv")

# Headers
detail_headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Referer": INDEX_URL
}

pdf_headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/pdf,*/*",
    "Connection": "close"
}


# -----------------------------------------------------
# 1. Request with retry mechanism
# -----------------------------------------------------

def request_with_retries(url, headers, use_session=False, attempts=3):

    for attempt in range(attempts):

        try:
            print(f"Request attempt {attempt + 1}/{attempts}")

            if use_session:
                response = session.get(
                    url,
                    headers=headers,
                    timeout=(15, 60)
                )
            else:
                response = requests.get(
                    url,
                    headers=headers,
                    timeout=(15, 90)
                )

            response.raise_for_status()
            return response

        except requests.exceptions.RequestException as error:

            print("Request failed:", error)

            if attempt == attempts - 1:
                raise

            time.sleep(2 ** attempt)


# -----------------------------------------------------
# 2. Save metadata checkpoint
# -----------------------------------------------------

metadata_fields = [
    "circular_number",
    "reference_number",
    "identifier_text",
    "date_of_issue",
    "department",
    "subject",
    "meant_for",
    "detail_url",
    "source",
    "archive_year",
    "attachment_count",
    "pdf_urls",
    "pdf_paths",
    "pdf_file_sizes",
    "sha256_hashes",
    "download_status",
    "download_error"
]

# Initialise additional metadata fields
for record in records:
    for field in metadata_fields:
        record.setdefault(field, "")


def save_metadata():

    with open(
        csv_path,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=metadata_fields,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(records)


# -----------------------------------------------------
# 3. Process individual circulars
# -----------------------------------------------------

total_records = len(records)

downloaded_count = 0
existing_count = 0
no_attachment_count = 0
failed_count = 0

print("\n========== STARTING BULK DOWNLOAD ==========")
print("Total circulars:", total_records)


for index, record in enumerate(records, start=1):

    print("\n" + "=" * 65)
    print(f"Processing {index}/{total_records}")
    print("Circular:", record["circular_number"])

    attachments = []
    saved_paths = []
    file_sizes = []
    hashes = []

    record["download_error"] = ""

    try:

        # ---------------------------------------------
        # A. Visit individual circular detail page
        # ---------------------------------------------

        detail_response = request_with_retries(
            record["detail_url"],
            detail_headers,
            use_session=True
        )

        detail_soup = BeautifulSoup(
            detail_response.text,
            "html.parser"
        )

        # ---------------------------------------------
        # B. Extract actual RBI PDF attachments
        # ---------------------------------------------

        pdf_links = detail_soup.find_all(
            "a",
            id=re.compile(r"^APDF_", re.I)
        )

        if not pdf_links:

            print("No PDF attachment found")

            record["download_status"] = "no_attachment"
            no_attachment_count += 1

            save_metadata()
            continue

        record["attachment_count"] = len(pdf_links)

        # ---------------------------------------------
        # C. Process every attachment
        # ---------------------------------------------

        safe_name = re.sub(
            r"[^A-Za-z0-9_-]+",
            "_",
            record["circular_number"]
        )

        attachment_failures = []

        for attachment_index, link in enumerate(
            pdf_links,
            start=1
        ):

            pdf_url = urljoin(
                record["detail_url"],
                link.get("href", "")
            )

            parent = link.find_parent("td")

            size_element = (
                parent.find(id=re.compile(r"^SPDF_", re.I))
                if parent else None
            )

            file_size = (
                size_element.get_text(" ", strip=True)
                if size_element else ""
            )

            # Preserve existing filename for single attachment
            if len(pdf_links) == 1:
                filename = f"{safe_name}.pdf"
            else:
                filename = (
                    f"{safe_name}_attachment_{attachment_index:02d}.pdf"
                )

            pdf_path = output_dir / filename

            print("\nPDF:", pdf_url)

            try:

                # -------------------------------------
                # D. Skip an existing valid PDF
                # -------------------------------------

                if (
                    pdf_path.exists()
                    and pdf_path.stat().st_size > 0
                    and pdf_path.read_bytes().startswith(b"%PDF-")
                ):

                    content = pdf_path.read_bytes()

                    print("Already downloaded. Skipping.")

                else:

                    # ---------------------------------
                    # E. Download PDF
                    # ---------------------------------

                    pdf_response = request_with_retries(
                        pdf_url,
                        pdf_headers,
                        use_session=False
                    )

                    content = pdf_response.content

                    # Validate PDF signature
                    if not content.startswith(b"%PDF-"):
                        raise ValueError(
                            "Downloaded content is not a valid PDF"
                        )

                    # Save PDF
                    pdf_path.write_bytes(content)

                    print("Downloaded successfully")

                # -------------------------------------
                # F. Calculate SHA-256
                # -------------------------------------

                file_hash = hashlib.sha256(
                    content
                ).hexdigest()

                saved_paths.append(str(pdf_path))
                file_sizes.append(file_size)
                hashes.append(file_hash)

                attachments.append(pdf_url)

            except Exception as error:

                print("Attachment failed:", error)

                attachment_failures.append(
                    f"{pdf_url}: {str(error)}"
                )

        # ---------------------------------------------
        # G. Update circular metadata
        # ---------------------------------------------

        record["pdf_urls"] = json.dumps(attachments)
        record["pdf_paths"] = json.dumps(saved_paths)
        record["pdf_file_sizes"] = json.dumps(file_sizes)
        record["sha256_hashes"] = json.dumps(hashes)

        if attachment_failures:
            record["download_status"] = "partial_failure"
            record["download_error"] = " | ".join(
                attachment_failures
            )
            failed_count += 1

        elif saved_paths:
            record["download_status"] = "success"
            downloaded_count += 1

        else:
            record["download_status"] = "failed"
            failed_count += 1

    except Exception as error:

        record["download_status"] = "failed"
        record["download_error"] = str(error)

        print("Circular processing failed:", error)

        failed_count += 1

    # ---------------------------------------------
    # H. Save progress after every circular
    # ---------------------------------------------

    save_metadata()

    print("\nCurrent progress:")
    print("Processed:", index, "/", total_records)
    print("Successful:", downloaded_count)
    print("No attachment:", no_attachment_count)
    print("Failed:", failed_count)

    # Be polite to RBI servers
    time.sleep(0.5)


# =====================================================
# FINAL SUMMARY
# =====================================================

print("\n" + "=" * 65)
print("BULK DOWNLOAD COMPLETED")
print("=" * 65)

print("Total circulars:", total_records)
print("Successful:", downloaded_count)
print("No attachment:", no_attachment_count)
print("Failed:", failed_count)

print("PDF directory:", output_dir.resolve())
print("Metadata file:", csv_path.resolve())
