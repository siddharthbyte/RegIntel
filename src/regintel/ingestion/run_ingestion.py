
from pathlib import Path

from regintel.ingestion.chunking import (
    load_parsed_document,
    create_chunks,
    export_chunks_to_csv
)


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

JSON_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "rbi"
    / "json"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "rbi"
    / "chunks"
    / "all_rbi_chunks.csv"
)


# --------------------------------------------------
# 2. CHUNKING CONFIGURATION
# --------------------------------------------------

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100


# --------------------------------------------------
# 3. INGESTION PIPELINE
# --------------------------------------------------

def run_ingestion():

    json_files = sorted(JSON_DIR.glob("*.json"))

    if not json_files:
        print(f"No JSON files found in: {JSON_DIR}")
        return

    all_chunks = []

    successful_documents = 0
    failed_documents = []

    print(f"Found {len(json_files)} JSON files.\n")

    for json_file in json_files:

        print(f"Processing: {json_file.name}")

        try:

            # Load parsed JSON
            parsed_document = load_parsed_document(json_file)

            # Generate chunks
            chunks = create_chunks(
                parsed_document=parsed_document,
                chunk_size=CHUNK_SIZE,
                chunk_overlap=CHUNK_OVERLAP
            )

            if not chunks:
                print("  No chunks generated.\n")
                failed_documents.append(json_file.name)
                continue

            all_chunks.extend(chunks)

            successful_documents += 1

            print(f"  Generated {len(chunks)} chunks.\n")

        except Exception as error:

            print(f"  ERROR: {error}\n")
            failed_documents.append(json_file.name)

    # --------------------------------------------------
    # 4. EXPORT CONSOLIDATED CSV
    # --------------------------------------------------

    if all_chunks:

        export_chunks_to_csv(
            chunks=all_chunks,
            output_path=OUTPUT_PATH
        )

    else:
        print("No chunks generated. CSV was not updated.")

    # --------------------------------------------------
    # 5. FINAL REPORT
    # --------------------------------------------------

    print("\n========== INGESTION SUMMARY ==========")

    print(f"Total JSON files:       {len(json_files)}")
    print(f"Successful documents:   {successful_documents}")
    print(f"Failed documents:       {len(failed_documents)}")
    print(f"Total chunks generated: {len(all_chunks)}")

    if failed_documents:
        print("\nFailed files:")

        for filename in failed_documents:
            print(f" - {filename}")

    print("=======================================")


if __name__ == "__main__":
    run_ingestion()
