# -------------------------------------------------------------
# container_pdf_splitter.py
# -------------------------------------------------------------
import json
from PyPDF2 import PdfReader, PdfWriter

def split_container_pdfs(master_pdf: bytes, extraction_json: dict, output_dir: str = "./output"):
    """
    Split the main PDF into container-wise PDFs using page ranges in extraction JSON.
    Avoid duplicate pages: if same page is already added for container, skip it.
    """

    import os
    os.makedirs(output_dir, exist_ok=True)

    created_files = []
    reader = PdfReader(master_pdf)

    if "containers" not in extraction_json:
        print("⚠ No 'containers' key found in extracted JSON")
        return []

    for container in extraction_json["containers"]:
        container_no = container.get("container_number", "UNKNOWN")

        writer = PdfWriter()
        print(f"\nProcessing: {container_no}")

        # Track added pages to prevent duplicates
        added_pages = set()

        # Loop through each section
        for section, pages in container.items():
            if section == "container_number":
                continue

            start = pages.get("page_start_number")
            end = pages.get("page_end_number")

            # Skip null entries
            if start in [None, "", "null"] or end in [None, "", "null"]:
                print(f"  Skipping section {section} (page range is NULL)")
                continue

            # Convert to int and adjust 0-index
            start = int(start) - 1
            end = int(end)

            print(f"  Adding pages {start+1} → {end} ({section})")

            for page_number in range(start, end):

                # ❗ Skip duplicate pages inside this container
                if page_number in added_pages:
                    print(f"     ⏩ Skipped duplicate page {page_number+1}")
                    continue

                try:
                    writer.add_page(reader.pages[page_number])
                    added_pages.add(page_number)  # mark as used
                except Exception as e:
                    print(f"  ❌ Error adding page {page_number+1}: {e}")

        # Save merged PDF
        out_path = f"{output_dir}/{container_no}.pdf"
        with open(out_path, "wb") as f:
            writer.write(f)

        print(f"  ✅ Saved: {out_path}")
        created_files.append(out_path)

    return created_files
