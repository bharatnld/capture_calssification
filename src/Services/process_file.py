import io, time, json
from datetime import datetime
from pdf2image import convert_from_bytes
import pytesseract
from Database.repository import DocumentRepo
from Services.ocr import extract_text_from_bytes
#from Models.gemini_multimodal import extract_with_gemini
from Services.extract_with_llm import extract_with_gemini
import re
import json_repair
# Config
import os
from dotenv import load_dotenv


load_dotenv()

POPPLER_PATH = os.getenv("POPPLER_PATH")
pytesseract.pytesseract.tesseract_cmd = os.getenv("TESSERACT_PATH")

def clean_llm_json(raw_text: str):
    # Remove markdown fences and stray backticks
    cleaned = re.sub(r"```(?:json)?", "", raw_text.strip(), flags=re.IGNORECASE | re.MULTILINE)
    cleaned = re.sub(r"```", "", cleaned, flags=re.MULTILINE).strip()

    # Trim to the JSON object boundaries
    if "{" in cleaned and "}" in cleaned:
        cleaned = cleaned[cleaned.find("{"): cleaned.rfind("}") + 1]

    # Fix trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)

    # Fix missing '},' between JSON objects
    cleaned = re.sub(r"}\s*{", "}, {", cleaned)

    # Remove duplicate commas
    cleaned = re.sub(r",\s*,", ",", cleaned)

    # Clean up any stray control characters
    cleaned = re.sub(r"[\x00-\x1F\x7F]", "", cleaned)

    return cleaned

async def process_image_file(
    file_bytes, filename: str, db
):
    start = time.time()

    

    #2. OCR (for fallback + prompt)
    #ocr_text,num_pages = await extract_text_from_bytes(file_bytes)
    example_schema = """{
  "containers": [
    {
      "container_number": "Container number printed on the document (e.g., MSKU1234567)",

      "invoice": {
        "page_start_number": "Start page number of the invoice section of this container else null",
        "page_end_number": "End page number of the invoice section of this container else null"
      },

      "bill_of_lading": {
        "page_start_number": "Start page number of the Bill of Lading section of this container else null",
        "page_end_number": "End page number of the Bill of Lading section of this container else null"
      },

      "packing_list": {
        "page_start_number": "Start page number of the packing_list section of this container else null",
        "page_end_number": "End page number of the packing_list section of this container else null"
      },

      "Phytosanitry_certificate": {
        "page_start_number": "Start page number of the PYTHOSANITRY certificate section of this container else null",
        "page_end_number": "End page number of the PYTHOSANITRY certificate section of this container else null"
      },

      "Export_certificate": {
        "page_start_number": "Start page number of the Export_certificate section with thier packing things also with this of this container else null if not exist.",
        "page_end_number": "End page number of the Export_certificate + packing things like same stamp on this so add in this section of this container if not exist."
      },

      "others": [
        {
          "document_name": "Other Document Name",
	        "startpagedocuments": "",
          "endpagedocuments": ""
        }
      ]
    }
  ]
}
"""


    prompt = f"""
You are an OCR-based PDF document parser.
Your only source of truth is:
- The extracted OCR text (per page)
- The visual layout of the PDF pages
You must NOT guess or infer anything that is not explicitly present.

Your tasks:

1. Extract all text from the provided PDF pages.then you check one by one page and track all container details and add correct container array.

2. Detect all container sections in the PDF.
   - A PDF may contain 0, 1, or multiple containers.
   - A container can be identified using:
        • Container Number (e.g., MSKU1234567, TRIU8058932, etc.)
        • B/L Number present in multiple pages
        • Invoice reference numbers that match across pages
        • Phytosanitary Certificate reference numbers
   - Some pages may reference containers indirectly via
        • Phyto number
        • B/L number
        • Export certificate ID
     You must associate pages correctly based ONLY on matching identifiers.

3. For each container, detect the page ranges for these document types:
   - Invoice
   - Bill of Lading
   - Packing List
   - PHYTOSANITARY Certificate
   - Export Certificate

   Rules:
   - A document may or may not appear.
   - Each type may appear as single or multiple pages.
   - If present, determine:
        page_start_number = first page where the document appears
        page_end_number   = last page where the document appears
   - If not present → both values must be null.

4. Fill the JSON schema **EXACTLY** as given below.
   - SAME key order
   - SAME structure
   - No additional fields
   - No renaming
   - No omissions
   - "others" must remain an array, even if empty.

STRICT NO-HALLUCINATION RULES:
- If a value is NOT explicitly visible in the OCR text or the PDF → return null.
- Do NOT invent container numbers or reference numbers.
- Do NOT assume any page belongs to any container unless identifiers match.
- Do NOT assume document types exist if not explicitly stated in text.
- Do NOT guess start or end page numbers.
- Do NOT add/remove/rename any JSON fields.
- Output ONLY valid JSON (followed by evidence section).
- If multiple containers exist → output multiple objects inside "containers".
- If NO containers detected → output:
  {{"containers": []}}

OUTPUT FORMAT:
1. First output → ONLY the filled JSON.
2. After the JSON, output a section labeled "#EVIDENCE".
   - Under #EVIDENCE, list the exact OCR text snippets used to justify every extracted field.
   - If a field is null, list the evidence as: "No matching text found".

JSON Schema to follow EXACTLY:
{example_schema}
"""

 



    # 5. Gemini Multimodal
    raw_output = await extract_with_gemini(prompt, file_bytes=file_bytes)
    
    # 6. Parse JSON
    try:
        cleaned = clean_llm_json(raw_output)
        extracted = json_repair.loads(cleaned)
    except Exception as e:
        extracted = {"raw_output": raw_output, "parsing_error": str(e)}

    # 7. Save to DB
    # doc_id = f"{filename}_{int(time.time())}"
    data = {
        # "id": doc_id,
        "id": filename,
        "properties": {
        #    "filename": filename,
            # "num_pages": num_pages,
        #     "processed_at": datetime.utcnow().isoformat(),
            "processing_time_sec": round(time.time() - start, 2),
        },
        "extracted_data": {"gpt_extraction_output": extracted},
    }
    # try:
    #     from Services.container_pdf_splitter import split_container_pdfs

    #     import io

    #     pdf_stream = io.BytesIO(file_bytes)

    #     created_files = split_container_pdfs(
    #         master_pdf=pdf_stream,
    #         extraction_json=extracted,
    #         output_dir=f"./output/{filename}"
    #     )

    #     data["split_pdfs"] = created_files

    # except Exception as e:
    #     data["split_pdfs_error"] = str(e)

    # # DocumentRepo().upsert(db, doc_id, data)
    # DocumentRepo().upsert(db, filename, data)
    return data

# from pdf2image import convert_from_bytes
# import io
# from google.genai import types

# def pdf_to_image_list(file_bytes):
#     pages = convert_from_bytes(file_bytes,poppler_path=POPPLER_PATH)  # → [PIL.Image, PIL.Image...]
#     image_bytes_list = []

#     for pg in pages:
#         buf = io.BytesIO()
#         pg.save(buf, format="JPEG")
#         buf.seek(0)
#         image_bytes_list.append(buf.read())   # save raw JPEG bytes

#     return image_bytes_list


# async def process_image_file(file_bytes, filename: str, db):
#     start = time.time()
#     example_schema = """{
#   "document_type": "Describe the document type here (e.g., BL packet, Export documents bundle).",

#   "pages": [
#     {
#       "page_number": "Exact page number in the PDF",

#       "container_number": "Container number found on this page (e.g., MSKU1234567). If not present, keep null.",

#       "phytosanitary_certificate": {
#         "certificate_number": "Phytosanitary certificate number on this page. If not present, keep null.",
#         "is_multi_page_certificate": "true if certificate continues to next page, else false"
#       },

#       "export_certificate": {
#         "certificate_number": "Export certificate number on this page (if exists), else null."
#       },

#       "bill_of_lading": {
#         "bl_number": "Bill of Lading number on this page if any, else null."
#       },

#       "detected_sections": [
#         "List sections detected on this page (e.g., ['BILL_OF_LADING', 'PHYTOSANITARY_CERTIFICATE'])"
#       ]
#     }
#   ]
# }

# """
#     prompt = f"""
#     You are an OCR document parser.

#     Your task:
#     1. Extract all text from the provided PDF file.
#     2. Detect all container sections inside the PDF.
#       - A single PDF may contain 1 or many containers.
#     3. For each container, identify the page ranges where these documents appear:
#       - Invoice
#       - Bill of Lading
#       - Packing List
#       - Certificate
#       (Some containers may have 1, 2, 3, or all 4 document types.)
#     4. Fill the JSON schema EXACTLY as given.

#     CRITICAL RULES:
#     - Output ONLY valid JSON.
#     - Keep the exact structure and field order.
#     - Do NOT add/remove/rename keys.
#     - If a value cannot be found → use null.
#     - If a document type does not appear for a container → fill both page numbers with null.
#     - If multiple containers exist → return multiple objects in "containers".
#     - If no container is detected → return: {{"containers": []}}

#     Schema:
#     {example_schema}
#     """
#     # Convert PDF → images
#     image_pages = pdf_to_image_list(file_bytes)

#     page_outputs = []
    
#     # --- Process each page separately ---
#     for idx, page_bytes in enumerate(image_pages, start=1):
#         print(f"Sending Page {idx} to LLM...")

#         raw_output = await extract_with_gemini(prompt, page_bytes)
#         raw_outputs = clean_llm_json(raw_output)
#         page_outputs.append({
#             "page_number": idx,
#             "raw_output": raw_outputs
#         })

#     import re
#     from collections import defaultdict

#     container_map = defaultdict(list)

#     for page in page_outputs:
#         page_num = page["page_number"]
#         raw_text = page["raw_output"]

#         # 1. Extract container number from text
#         match = re.search(r"[A-Z]{4}\d{7}", raw_text)
#         container_number = match.group(0) if match else "UNKNOWN"

#         # 2. Extract optional certificate numbers from text
#         phytosanitary_cert = None
#         cert_match = re.search(r"(PHYTO|PHYTOSANITARY).*?(\d+)", raw_text, re.I)
#         if cert_match:
#             phytosanitary_cert = cert_match.group(2)

#         bl_number = None
#         bl_match = re.search(r"BL[:\s\-]*([A-Z0-9]+)", raw_text, re.I)
#         if bl_match:
#             bl_number = bl_match.group(1)

#         # 3. Append into container-wise map
#         container_map[container_number].append({
#             "page_number": page_num,
#             "raw_output": raw_text,
#             "phytosanitary_certificate_number": phytosanitary_cert,
#             "bl_number": bl_number
#         })
#     final_schema_output = {
#     "containers": []
#     }

#     for container, pages in container_map.items():
#         final_schema_output["containers"].append({
#             "container_number": container,
#             "pages": pages
#         })

#     # --- Save merged JSON ---
#     data = {
#         "id": filename,
#         "properties": {
#             "processing_time_sec": round(time.time() - start, 2),
#         },
#         "page_wise_extraction": page_outputs,
#         "extracted_data": final_schema_output
#     }

#     # Save to DB
#     DocumentRepo().upsert(db, filename, data)

#     return data

    