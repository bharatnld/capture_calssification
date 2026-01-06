# # import io
# # import json
# # from typing import Dict, List
# # from PyPDF2 import PdfMerger

# # from Services.extract_with_llm import extract_with_gemini
# # import re
# # import json

# # def safe_json_load(raw_output: str) -> dict:
# #     if not raw_output:
# #         raise ValueError("Empty response from model")

# #     # Remove markdown fences if present
# #     cleaned = raw_output.strip()
# #     cleaned = cleaned.replace("```json", "").replace("```", "").strip()

# #     # Extract first JSON object
# #     match = re.search(r"\{[\s\S]*\}", cleaned)
# #     if not match:
# #         raise ValueError(f"No JSON found in model output: {cleaned[:200]}")

# #     json_text = match.group(0)

# #     return json.loads(json_text)

# # # ================================
# # # MASTER PROMPT (ONE ONLY)
# # # ================================
# # MASTER_PROMPT = """
# # SYSTEM ROLE:

# # You are an expert AI system specialized in INTERNATIONAL SHIPPING DOCUMENT
# # CLASSIFICATION with STRICT CONTAINER-WISE ACCURACY.

# # You must follow a TWO-STAGE DECISION PROCESS inside ONE response.

# # --------------------------------------
# # INPUT DATA (STAGE 1 — TEXT ONLY)
# # --------------------------------------

# # Email Subject:
# # {EMAIL_SUBJECT}

# # Email Body:
# # {EMAIL_BODY}

# # Attached PDF Filenames (order preserved):
# # {PDF_FILE_NAMES}

# # --------------------------------------
# # VALID CONTAINERS (ONLY THESE)
# # --------------------------------------
# # - BILL_OF_LADING
# # - INVOICE
# # - PACKING_LIST
# # - FLN
# # - CMR
# # - OTHER

# # --------------------------------------
# # STAGE 1 — TEXT-ONLY CLASSIFICATION
# # --------------------------------------

# # Rules:
# # 1. Use ONLY subject, body, and PDF filenames.
# # 2. Do NOT use PDF content.
# # 3. Do NOT guess.
# # 4. Each PDF must have exactly ONE container.
# # 5. If unclear, mark as "UNSURE".

# # --------------------------------------
# # STAGE 2 — VISION FALLBACK (ONLY IF NEEDED)
# # --------------------------------------

# # If any PDF is marked UNSURE:
# # - You will receive a MERGED PDF of all attachments.
# # - Page order is preserved.

# # Rules:
# # 1. Analyze pages visually.
# # 2. Decide which pages belong to which PDF.
# # 3. Assign ONE container per document.
# # 4. Pages of same document must share container.

# # --------------------------------------
# # FINAL OUTPUT (JSON ONLY)
# # --------------------------------------

# # {{
# #   "stage_1_results": [
# #     {{
# #       "pdf_filename": "STRING",
# #       "container": "BILL_OF_LADING | INVOICE | PACKING_LIST | FLN | CMR | UNSURE",
# #       "reason": "TEXT BASED REASON"
# #     }}
# #   ],
# #   "stage_2_results": [
# #     {{
# #       "pdf_filename": "STRING",
# #       "container": "BILL_OF_LADING | INVOICE | PACKING_LIST | FLN | CMR | OTHER",
# #       "pages": [1,2,3],
# #       "reason": "VISUAL EVIDENCE"
# #     }}
# #   ]
# # }}

# # STRICT RULES:
# # - NEVER reclassify PDFs already decided in Stage 1
# # - NEVER mix pages across containers
# # - Output VALID JSON ONLY
# # """



# # # ================================
# # # PDF MERGE HELPER
# # # ================================
# # def merge_pdfs(pdf_files: List[Dict]) -> bytes:
# #     merger = PdfMerger()
# #     for pdf in pdf_files:
# #         merger.append(io.BytesIO(pdf["bytes"]))

# #     output = io.BytesIO()
# #     merger.write(output)
# #     merger.close()
# #     return output.getvalue()

# # CONTAINER_REGEX = r"\b[A-Z]{4}\d{7}\b"

# # def extract_container_numbers(text: str) -> List[str]:
# #     return list(set(re.findall(CONTAINER_REGEX, text.upper())))


# # from collections import defaultdict

# # async def process_email_file(email_payload: dict, db):
# #     subject = email_payload.get("subject", "")
# #     body = email_payload.get("body", "")
# #     pdf_files = email_payload.get("pdf_files", [])

# #     if not pdf_files:
# #         return {"status": "no_pdfs"}

# #     pdf_names = [p["filename"] for p in pdf_files]

# #     # ============================
# #     # STAGE 1 — TEXT ONLY
# #     # ============================
# #     prompt = MASTER_PROMPT.format(
# #         EMAIL_SUBJECT=subject,
# #         EMAIL_BODY=body,
# #         PDF_FILE_NAMES=pdf_names
# #     )

# #     raw_output = await extract_with_gemini(prompt)

# #     try:
# #         response = safe_json_load(raw_output)
# #     except Exception as e:
# #         return {
# #             "status": "error",
# #             "reason": "Invalid model JSON output (stage 1)",
# #             "raw_output": raw_output[:500],
# #             "error": str(e)
# #         }

# #     stage_1 = response.get("stage_1_results", [])

# #     unsure_pdfs = {
# #         r["pdf_filename"]
# #         for r in stage_1
# #         if r["container"] == "UNSURE"
# #     }

# #     # ============================
# #     # STAGE 2 — PDF VISION
# #     # ============================
# #     stage_2 = []

# #     if unsure_pdfs:
# #         merged_pdf_bytes = merge_pdfs(pdf_files)

# #         raw_output = await extract_with_gemini(
# #             prompt=prompt,
# #             file_bytes=merged_pdf_bytes
# #         )

# #         try:
# #             response = safe_json_load(raw_output)
# #             stage_2 = response.get("stage_2_results", [])
# #         except Exception as e:
# #             return {
# #                 "status": "error",
# #                 "reason": "Invalid model JSON output (stage 2)",
# #                 "raw_output": raw_output[:500],
# #                 "error": str(e)
# #             }

# #     # ============================
# #     # CONTAINER NUMBER MAPPING
# #     # ============================
# #     # container_number → document_type → pdfs
# #     container_map = defaultdict(lambda: defaultdict(set))

# #     def get_container_numbers_for_pdf(filename: str) -> List[str]:
# #         text = f"{subject} {body} {filename}"
# #         numbers = extract_container_numbers(text)
# #         return numbers if numbers else ["UNKNOWN"]

# #     # Stage 1 documents
# #     for r in stage_1:
# #         if r["container"] == "UNSURE":
# #             continue

# #         pdf = r["pdf_filename"]
# #         doc_type = r["container"]

# #         for cn in get_container_numbers_for_pdf(pdf):
# #             container_map[cn][doc_type].add(pdf)

# #     # Stage 2 documents
# #     for r in stage_2:
# #         pdf = r["pdf_filename"]
# #         doc_type = r["container"]

# #         for cn in get_container_numbers_for_pdf(pdf):
# #             container_map[cn][doc_type].add(pdf)

# #     # ============================
# #     # FINAL RESPONSE (CORRECT)
# #     # ============================
# #     final_containers = []

# #     for cn, docs in container_map.items():
# #         final_containers.append({
# #             "container_number": cn,
# #             "documents": {
# #                 doc_type: sorted(list(pdfs))
# #                 for doc_type, pdfs in docs.items()
# #             }
# #         })

# #     return {
# #         "status": "success",
# #         "containers": final_containers
# #     }




# # import io
# # import json
# # import re
# # from typing import Dict, List
# # from PyPDF2 import PdfReader, PdfMerger

# # from Services.extract_with_llm import extract_with_gemini


# # # =========================================================
# # # SAFE JSON PARSER
# # # =========================================================
# # def safe_json_load(raw_output: str) -> dict:
# #     if not raw_output:
# #         raise ValueError("Empty response from model")

# #     cleaned = raw_output.strip()
# #     cleaned = cleaned.replace("```json", "").replace("```", "").strip()

# #     match = re.search(r"\{[\s\S]*\}", cleaned)
# #     if not match:
# #         raise ValueError("No JSON object found in model output")

# #     return json.loads(match.group(0))


# # # =========================================================
# # # MASTER PROMPT (ONE ONLY)
# # # =========================================================
# # MASTER_PROMPT = """
# # SYSTEM ROLE:
# # You are an expert AI for INTERNATIONAL SHIPPING DOCUMENT CLASSIFICATION
# # with STRICT CONTAINER-WISE ACCURACY.

# # --------------------------------------------------
# # STAGE 1 — TEXT ONLY
# # --------------------------------------------------
# # Email Subject:
# # {EMAIL_SUBJECT}

# # Email Body:
# # {EMAIL_BODY}

# # Attached PDF Filenames (order preserved):
# # {PDF_FILE_NAMES}

# # Rules:
# # - Use ONLY text and filenames
# # - Assign container_number ONLY if explicitly visible
# # - If container unclear → mark UNSURE
# # - Do NOT guess

# # --------------------------------------------------
# # STAGE 2 — VISION (ONLY IF REQUIRED)
# # --------------------------------------------------
# # If any document is UNSURE:
# # - You will receive a MERGED PDF
# # - Pages are sequential

# # Your task:
# # 1. Identify container number on each page
# # 2. Identify document type
# # 3. Group pages by container + document type

# # --------------------------------------------------
# # DOCUMENT TYPES (ONLY THESE)
# # --------------------------------------------------
# # - INVOICE
# # - BILL_OF_LADING
# # - PACKING_LIST
# # - PHYTO_CERTIFICATE
# # - EXPORT_CERTIFICATE
# # - OTHER

# # --------------------------------------------------
# # FINAL OUTPUT (JSON ONLY)
# # --------------------------------------------------
# # {{
# #   "vision_results": [
# #     {{
# #       "merged_page_number": 1,
# #       "container_number": "MSKU1234567",
# #       "document_type": "INVOICE",
# #       "reason": "Visual evidence"
# #     }}
# #   ]
# # }}

# # STRICT:
# # - Output VALID JSON ONLY
# # """

# # # =========================================================
# # # PDF MERGE + PAGE INDEX
# # # =========================================================
# # def merge_pdfs_with_index(pdf_files: List[Dict]):
# #     merger = PdfMerger()
# #     page_index = []

# #     merged_page = 1

# #     for pdf in pdf_files:
# #         reader = PdfReader(io.BytesIO(pdf["bytes"]))
# #         pdf_name = pdf["filename"]

# #         for i in range(len(reader.pages)):
# #             page_index.append({
# #                 "merged_page": merged_page,
# #                 "original_pdf": pdf_name,
# #                 "original_page": i + 1
# #             })
# #             merged_page += 1

# #         merger.append(io.BytesIO(pdf["bytes"]))

# #     output = io.BytesIO()
# #     merger.write(output)
# #     merger.close()

# #     return output.getvalue(), page_index


# # # =========================================================
# # # MAIN PROCESS FUNCTION
# # # =========================================================
# # async def process_email_file(email_payload: dict, db):
# #     subject = email_payload.get("subject", "")
# #     body = email_payload.get("body", "")
# #     pdf_files = email_payload.get("pdf_files", [])

# #     if not pdf_files:
# #         return {"status": "no_pdfs"}

# #     pdf_names = [p["filename"] for p in pdf_files]

# #     # -----------------------------------------------------
# #     # STAGE 1 — TEXT ONLY (NO PDF SENT)
# #     # -----------------------------------------------------
# #     prompt = MASTER_PROMPT.format(
# #         EMAIL_SUBJECT=subject,
# #         EMAIL_BODY=body,
# #         PDF_FILE_NAMES=pdf_names
# #     )

# #     raw_output = await extract_with_gemini(prompt)

# #     # If model already fails → fallback directly
# #     try:
# #         stage1_response = safe_json_load(raw_output)
# #     except Exception:
# #         stage1_response = {}

# #     # -----------------------------------------------------
# #     # STAGE 2 — VISION REQUIRED
# #     # -----------------------------------------------------
# #     merged_pdf, page_index = merge_pdfs_with_index(pdf_files)

# #     raw_output = await extract_with_gemini(
# #         prompt=prompt,
# #         file_bytes=merged_pdf
# #     )

# #     response = safe_json_load(raw_output)
# #     vision_results = response.get("vision_results", [])

# #     # -----------------------------------------------------
# #     # BUILD PAGE LOOKUP
# #     # -----------------------------------------------------
# #     page_lookup = {
# #         p["merged_page"]: p
# #         for p in page_index
# #     }

# #     # -----------------------------------------------------
# #     # CONTAINER-WISE AGGREGATION
# #     # -----------------------------------------------------
# #     containers = {}

# #     for page in vision_results:
# #         merged_page = page["merged_page_number"]
# #         container_no = page["container_number"]
# #         doc_type = page["document_type"]

# #         original = page_lookup[merged_page]

# #         if container_no not in containers:
# #             containers[container_no] = {
# #                 "container_number": container_no,
# #                 "invoice": None,
# #                 "bill_of_lading": None,
# #                 "packing_list": None,
# #                 "phytosanitary_certificate": None,
# #                 "export_certificate": None,
# #                 "others": []
# #             }

# #         section_map = {
# #             "INVOICE": "invoice",
# #             "BILL_OF_LADING": "bill_of_lading",
# #             "PACKING_LIST": "packing_list",
# #             "PHYTO_CERTIFICATE": "phytosanitary_certificate",
# #             "EXPORT_CERTIFICATE": "export_certificate"
# #         }

# #         if doc_type in section_map:
# #             key = section_map[doc_type]
# #             existing = containers[container_no][key]

# #             if not existing:
# #                 containers[container_no][key] = {
# #                     "pdf_name": original["original_pdf"],
# #                     "page_start_number": original["original_page"],
# #                     "page_end_number": original["original_page"]
# #                 }
# #             else:
# #                 existing["page_end_number"] = original["original_page"]

# #         else:
# #             containers[container_no]["others"].append({
# #                 "document_name": doc_type,
# #                 "pdf_name": original["original_pdf"],
# #                 "startpagedocuments": original["original_page"],
# #                 "endpagedocuments": original["original_page"]
# #             })

# #     # -----------------------------------------------------
# #     # FINAL RESPONSE
# #     # -----------------------------------------------------
# #     return {
# #         "status": "success",
# #         "containers": list(containers.values())
# #     }

# # import io
# # import json
# # import re
# # from typing import Dict, List

# # from PyPDF2 import PdfReader, PdfMerger
# # from Services.extract_with_llm import extract_with_gemini


# # # =========================================================
# # # SAFE JSON PARSER
# # # =========================================================
# # def safe_json_load(raw_output: str) -> dict:
# #     if not raw_output:
# #         raise ValueError("Empty response from model")

# #     cleaned = raw_output.strip()
# #     cleaned = cleaned.replace("```json", "").replace("```", "").strip()

# #     match = re.search(r"\{[\s\S]*\}", cleaned)
# #     if not match:
# #         raise ValueError("No JSON object found in model output")

# #     return json.loads(match.group(0))


# # MASTER_PROMPT = """
# # SYSTEM ROLE:
# # You are an expert AI system for INTERNATIONAL SHIPPING DOCUMENT CLASSIFICATION.
# # Your highest priority is STRICT CONTAINER-WISE ACCURACY.
# # Never guess. Never infer without evidence.

# # ==================================================
# # STAGE 1 — TEXT-ONLY ANALYSIS (NO VISION)
# # ==================================================
# # Email Subject:
# # {EMAIL_SUBJECT}

# # Email Body:
# # {EMAIL_BODY}

# # Attached PDF Filenames (order preserved):
# # {PDF_FILE_NAMES}

# # RULES:
# # - Use ONLY text and filenames
# # - Assign container_number ONLY if explicitly mentioned
# # - If unclear → use "UNSURE"
# # - Do NOT guess

# # ==================================================
# # STAGE 2 — VISION-BASED ANALYSIS
# # ==================================================
# # If required, analyze merged PDF pages.

# # Tasks per page:
# # 1) Detect container number
# # 2) Detect document type
# # 3) Treat each page independently

# # ==================================================
# # ALLOWED DOCUMENT TYPES
# # ==================================================
# # - INVOICE
# # - BILL_OF_LADING
# # - PACKING_LIST
# # - PHYTO_CERTIFICATE
# # - EXPORT_CERTIFICATE
# # - OTHER

# # ==================================================
# # FINAL OUTPUT (JSON ONLY)
# # ==================================================
# # {{ 
# #   "vision_results": [
# #     {{
# #       "merged_page_number": 1,
# #       "container_number": "MSKU1234567 | UNSURE",
# #       "document_type": "INVOICE | BILL_OF_LADING | PACKING_LIST | PHYTO_CERTIFICATE | EXPORT_CERTIFICATE | OTHER",
# #       "reason": "Visual or textual evidence"
# #     }}
# #   ]
# # }}

# # ==================================================
# # STRICT RULES
# # ==================================================
# # - Output VALID JSON ONLY
# # - Do NOT use markdown
# # - Do NOT add explanations
# # """

# # # =========================================================
# # # MERGE PDFs + PAGE INDEX (WITH ZIP NAME)
# # # =========================================================
# # def merge_pdfs_with_index(pdf_files: List[Dict]):
# #     merger = PdfMerger()
# #     page_index = []

# #     merged_page = 1

# #     for pdf in pdf_files:
# #         reader = PdfReader(io.BytesIO(pdf["bytes"]))

# #         pdf_name = pdf["filename"]
# #         zip_name = pdf.get("zip_name")

# #         for i in range(len(reader.pages)):
# #             page_index.append({
# #                 "merged_page": merged_page,
# #                 "original_pdf": pdf_name,
# #                 "original_page": i + 1,
# #                 "zip_name": zip_name
# #             })
# #             merged_page += 1

# #         merger.append(io.BytesIO(pdf["bytes"]))

# #     output = io.BytesIO()
# #     merger.write(output)
# #     merger.close()

# #     return output.getvalue(), page_index


# # # =========================================================
# # # MAIN PROCESS FUNCTION
# # # =========================================================
# # async def process_email_file(email_payload: dict, db):
# #     subject = email_payload.get("subject", "")
# #     body = email_payload.get("body", "")
# #     pdf_files = email_payload.get("pdf_files", [])

# #     if not pdf_files:
# #         return {"status": "no_pdfs"}

# #     pdf_names = [p["filename"] for p in pdf_files]

# #     # --------------------------------------------------
# #     # STAGE 1 — TEXT
# #     # --------------------------------------------------
# #     prompt = MASTER_PROMPT.format(
# #         EMAIL_SUBJECT=subject,
# #         EMAIL_BODY=body,
# #         PDF_FILE_NAMES=pdf_names
# #     )

# #     try:
# #         raw_output = await extract_with_gemini(prompt)
# #         _ = safe_json_load(raw_output)
# #     except Exception:
# #         pass  # force vision stage

# #     # --------------------------------------------------
# #     # STAGE 2 — VISION
# #     # --------------------------------------------------
# #     merged_pdf, page_index = merge_pdfs_with_index(pdf_files)

# #     raw_output = await extract_with_gemini(
# #         prompt=prompt,
# #         file_bytes=merged_pdf
# #     )

# #     response = safe_json_load(raw_output)
# #     vision_results = response.get("vision_results", [])

# #     # --------------------------------------------------
# #     # PAGE LOOKUP
# #     # --------------------------------------------------
# #     page_lookup = {p["merged_page"]: p for p in page_index}

# #     # --------------------------------------------------
# #     # CONTAINER AGGREGATION
# #     # --------------------------------------------------
# #     containers = {}

# #     section_map = {
# #         "INVOICE": "invoice",
# #         "BILL_OF_LADING": "bill_of_lading",
# #         "PACKING_LIST": "packing_list",
# #         "PHYTO_CERTIFICATE": "phytosanitary_certificate",
# #         "EXPORT_CERTIFICATE": "export_certificate"
# #     }

# #     for page in vision_results:
# #         merged_page = page["merged_page_number"]
# #         container_no = page["container_number"]
# #         doc_type = page["document_type"]

# #         original = page_lookup[merged_page]

# #         if container_no not in containers:
# #             containers[container_no] = {
# #                 "container_number": container_no,
# #                 "invoice": None,
# #                 "bill_of_lading": None,
# #                 "packing_list": None,
# #                 "phytosanitary_certificate": None,
# #                 "export_certificate": None,
# #                 "others": []
# #             }

# #         if doc_type in section_map:
# #             key = section_map[doc_type]
# #             existing = containers[container_no][key]

# #             if not existing:
# #                 containers[container_no][key] = {
# #                     "pdf_name": original["original_pdf"],
# #                     "zip_name": original["zip_name"],
# #                     "page_start_number": original["original_page"],
# #                     "page_end_number": original["original_page"]
# #                 }
# #             else:
# #                 existing["page_end_number"] = original["original_page"]

# #         else:
# #             containers[container_no]["others"].append({
# #                 "document_name": doc_type,
# #                 "pdf_name": original["original_pdf"],
# #                 "zip_name": original["zip_name"],
# #                 "startpagedocuments": original["original_page"],
# #                 "endpagedocuments": original["original_page"]
# #             })

# #     # --------------------------------------------------
# #     # FINAL RESPONSE
# #     # --------------------------------------------------
# #     return {
# #         "status": "success",
# #         "containers": list(containers.values())
# #     }


# import io
# import json
# import re
# from typing import Dict, List

# from PyPDF2 import PdfReader, PdfMerger
# from Services.extract_with_llm import extract_with_gemini


# # =========================================================
# # SAFE JSON PARSER
# # =========================================================
# def safe_json_load(raw_output: str) -> dict:
#     if not raw_output:
#         raise ValueError("Empty response from model")

#     cleaned = raw_output.strip()
#     cleaned = cleaned.replace("```json", "").replace("```", "").strip()

#     match = re.search(r"\{[\s\S]*\}", cleaned)
#     if not match:
#         raise ValueError("No JSON object found in model output")

#     return json.loads(match.group(0))


# # =========================================================
# # MASTER PROMPT
# # =========================================================
# MASTER_PROMPT = """
# SYSTEM ROLE:
# You are an expert AI system for INTERNATIONAL SHIPPING DOCUMENT CLASSIFICATION.
# Your highest priority is STRICT CONTAINER-WISE ACCURACY.
# Never guess. Never infer without evidence.

# ==================================================
# STAGE 1 — TEXT-ONLY ANALYSIS
# ==================================================
# Email Subject:
# {EMAIL_SUBJECT}

# Email Body:
# {EMAIL_BODY}

# Attached PDF Filenames (order preserved):
# {PDF_FILE_NAMES}

# RULES:
# - Use ONLY text and filenames
# - Assign container_number ONLY if explicitly mentioned
# - If unclear → use "UNSURE"
# - Do NOT guess

# ==================================================
# STAGE 2 — VISION-BASED ANALYSIS
# ==================================================
# You will receive a MERGED PDF.
# Each page may belong to a different container.

# Tasks per page:
# 1) Detect container number
# 2) Detect document type
# 3) Treat EACH PAGE independently

# ==================================================
# ALLOWED DOCUMENT TYPES
# ==================================================
# - INVOICE
# - BILL_OF_LADING
# - PACKING_LIST
# - PHYTO_CERTIFICATE
# - EXPORT_CERTIFICATE
# - OTHER

# ==================================================
# FINAL OUTPUT (JSON ONLY)
# ==================================================
# {{
#   "vision_results": [
#     {{
#       "merged_page_number": 1,
#       "container_number": "MSKU1234567 | UNSURE",
#       "document_type": "INVOICE | BILL_OF_LADING | PACKING_LIST | PHYTO_CERTIFICATE | EXPORT_CERTIFICATE | OTHER",
#       "reason": "Visual or textual evidence"
#     }}
#   ]
# }}

# STRICT:
# - Output VALID JSON ONLY
# - No markdown
# - No explanations
# """


# # =========================================================
# # MERGE PDFs + PAGE INDEX (ZIP AWARE)
# # =========================================================
# def merge_pdfs_with_index(pdf_files: List[Dict]):
#     merger = PdfMerger()
#     page_index = []
#     merged_page = 1

#     for pdf in pdf_files:
#         reader = PdfReader(io.BytesIO(pdf["bytes"]))

#         for i in range(len(reader.pages)):
#             page_index.append({
#                 "merged_page": merged_page,
#                 "original_pdf": pdf["filename"],
#                 "original_page": i + 1,
#                 "zip_name": pdf.get("zip_name")
#             })
#             merged_page += 1

#         merger.append(io.BytesIO(pdf["bytes"]))

#     output = io.BytesIO()
#     merger.write(output)
#     merger.close()

#     return output.getvalue(), page_index


# # =========================================================
# # MAIN PROCESS FUNCTION
# # =========================================================
# async def process_email_file(email_payload: dict, db):
#     subject = email_payload.get("subject", "")
#     body = email_payload.get("body", "")
#     pdf_files = email_payload.get("pdf_files", [])

#     if not pdf_files:
#         return {"status": "no_pdfs"}

#     pdf_names = [p["filename"] for p in pdf_files]

#     # --------------------------------------------------
#     # PROMPT
#     # --------------------------------------------------
#     prompt = MASTER_PROMPT.format(
#         EMAIL_SUBJECT=subject,
#         EMAIL_BODY=body,
#         PDF_FILE_NAMES=pdf_names
#     )

#     # --------------------------------------------------
#     # ALWAYS USE VISION (page is truth)
#     # --------------------------------------------------
#     merged_pdf, page_index = merge_pdfs_with_index(pdf_files)

#     raw_output = await extract_with_gemini(
#         prompt=prompt,
#         file_bytes=merged_pdf
#     )

#     response = safe_json_load(raw_output)
#     vision_results = response.get("vision_results", [])

#     # --------------------------------------------------
#     # PAGE LOOKUP
#     # --------------------------------------------------
#     page_lookup = {p["merged_page"]: p for p in page_index}

#     # --------------------------------------------------
#     # PAGE BUCKET (CORE RULE APPLIED)
#     # container + doc + pdf + zip → pages
#     # --------------------------------------------------
#     page_bucket = {}

#     for page in vision_results:
#         merged_page = page["merged_page_number"]
#         container_no = page["container_number"]
#         doc_type = page["document_type"]

#         original = page_lookup.get(merged_page)
#         if not original:
#             continue

#         bucket_key = (
#             container_no,
#             doc_type,
#             original["original_pdf"],
#             original["zip_name"]
#         )

#         if bucket_key not in page_bucket:
#             page_bucket[bucket_key] = {
#                 "container_number": container_no,
#                 "document_type": doc_type,
#                 "pdf_name": original["original_pdf"],
#                 "zip_name": original["zip_name"],
#                 "pages": []
#             }

#         page_bucket[bucket_key]["pages"].append(original["original_page"])

#     # --------------------------------------------------
#     # FINAL CONTAINER-WISE STRUCTURE
#     # --------------------------------------------------
#     containers = {}

#     section_map = {
#         "INVOICE": "invoice",
#         "BILL_OF_LADING": "bill_of_lading",
#         "PACKING_LIST": "packing_list",
#         "PHYTO_CERTIFICATE": "phytosanitary_certificate",
#         "EXPORT_CERTIFICATE": "export_certificate"
#     }

#     for item in page_bucket.values():
#         cn = item["container_number"]
#         doc_type = item["document_type"]
#         pages = sorted(item["pages"])

#         if cn not in containers:
#             containers[cn] = {
#                 "container_number": cn,
#                 "invoice": None,
#                 "bill_of_lading": None,
#                 "packing_list": None,
#                 "phytosanitary_certificate": None,
#                 "export_certificate": None,
#                 "others": []
#             }

#         entry = {
#             "pdf_name": item["pdf_name"],
#             "zip_name": item["zip_name"],
#             "page_start_number": pages[0],
#             "page_end_number": pages[-1]
#         }

#         if doc_type in section_map:
#             containers[cn][section_map[doc_type]] = entry
#         else:
#             containers[cn]["others"].append({
#                 "document_name": doc_type,
#                 **entry
#             })

#     # --------------------------------------------------
#     # FINAL RESPONSE
#     # --------------------------------------------------
#     return {
#         "status": "success",
#         "containers": list(containers.values())
#     }


















# import io
# import json
# import re
# from typing import Dict, List
# from collections import defaultdict

# from PyPDF2 import PdfReader, PdfMerger
# from Services.extract_with_llm import extract_with_gemini


# # =========================================================
# # SAFE JSON PARSER
# # =========================================================
# def safe_json_load(raw_output: str) -> dict:
#     if not raw_output:
#         raise ValueError("Empty response from model")

#     cleaned = raw_output.strip()
#     cleaned = cleaned.replace("```json", "").replace("```", "").strip()

#     match = re.search(r"\{[\s\S]*\}", cleaned)
#     if not match:
#         raise ValueError("No JSON object found in model output")

#     return json.loads(match.group(0))


# # =========================================================
# # MASTER PROMPT
# # =========================================================
# MASTER_PROMPT = """
# SYSTEM ROLE:
# You are an expert AI system for INTERNATIONAL SHIPPING DOCUMENT CLASSIFICATION.
# Your highest priority is STRICT CONTAINER-WISE ACCURACY.
# Never guess. Never infer without evidence.

# ==================================================
# STAGE 1 — TEXT-ONLY ANALYSIS
# ==================================================
# Email Subject:
# {EMAIL_SUBJECT}

# Email Body:
# {EMAIL_BODY}

# Attached PDF Filenames:
# {PDF_FILE_NAMES}

# ==================================================
# STAGE 2 — VISION-BASED ANALYSIS
# ==================================================
# You will receive a MERGED PDF (ONLY PDFs FROM SAME ZIP).

# Tasks per page:
# 1) Detect container number
# 2) Detect document type
# 3) Treat EACH PAGE independently

# ==================================================
# ALLOWED DOCUMENT TYPES
# ==================================================
# - INVOICE
# - BILL_OF_LADING
# - PACKING_LIST
# - PHYTO_CERTIFICATE
# - EXPORT_CERTIFICATE
# - OTHER

# ==================================================
# FINAL OUTPUT (JSON ONLY)
# ==================================================
# {{
#   "vision_results": [
#     {{
#       "merged_page_number": 1,
#       "container_number": "MSKU1234567 | UNSURE",
#       "document_type": "INVOICE | BILL_OF_LADING | PACKING_LIST | PHYTO_CERTIFICATE | EXPORT_CERTIFICATE | OTHER",
#       "reason": "Visual evidence"
#     }}
#   ]
# }}

# STRICT:
# - JSON ONLY
# - NO explanations
# """



# # =========================================================
# # MERGE PDFs (ZIP-SCOPED)
# # =========================================================
# def merge_pdfs_with_index(pdf_files: List[Dict]):
#     merger = PdfMerger()
#     page_index = []
#     merged_page = 1

#     for pdf in pdf_files:
#         reader = PdfReader(io.BytesIO(pdf["bytes"]))

#         for i in range(len(reader.pages)):
#             page_index.append({
#                 "merged_page": merged_page,
#                 "original_pdf": pdf["filename"],
#                 "original_page": i + 1,
#                 "zip_name": pdf.get("zip_name")
#             })
#             merged_page += 1

#         merger.append(io.BytesIO(pdf["bytes"]))

#     output = io.BytesIO()
#     merger.write(output)
#     merger.close()

#     return output.getvalue(), page_index



# # =========================================================
# # PROCESS SINGLE ZIP
# # =========================================================
# async def process_single_zip(zip_name, pdf_files, subject, body):
#     merged_pdf, page_index = merge_pdfs_with_index(pdf_files)

#     prompt = MASTER_PROMPT.format(
#         EMAIL_SUBJECT=subject,
#         EMAIL_BODY=body,
#         PDF_FILE_NAMES=[p["filename"] for p in pdf_files]
#     )

#     raw_output = await extract_with_gemini(
#         prompt=prompt,
#         file_bytes=merged_pdf
#     )

#     response = safe_json_load(raw_output)
#     vision_results = response.get("vision_results", [])

#     if not vision_results:
#         return []

#     page_lookup = {p["merged_page"]: p for p in page_index}

#     # --------------------------------------------
#     # PAGE BUCKET
#     # zip + container + doc + pdf → pages
#     # --------------------------------------------
#     page_bucket = {}

#     for page in vision_results:
#         merged_page = page["merged_page_number"]
#         container_no = page["container_number"]
#         doc_type = page["document_type"]

#         original = page_lookup.get(merged_page)
#         if not original:
#             continue

#         key = (
#             zip_name,
#             container_no,
#             doc_type,
#             original["original_pdf"]
#         )

#         if key not in page_bucket:
#             page_bucket[key] = {
#                 "container_number": container_no,
#                 "document_type": doc_type,
#                 "pdf_name": original["original_pdf"],
#                 "zip_name": zip_name,
#                 "pages": []
#             }

#         page_bucket[key]["pages"].append(original["original_page"])

#     # --------------------------------------------
#     # CONTAINER AGGREGATION
#     # --------------------------------------------
#     containers = {}

#     section_map = {
#         "INVOICE": "invoice",
#         "BILL_OF_LADING": "bill_of_lading",
#         "PACKING_LIST": "packing_list",
#         "PHYTO_CERTIFICATE": "phytosanitary_certificate",
#         "EXPORT_CERTIFICATE": "export_certificate"
#     }

#     for item in page_bucket.values():
#         cn = item["container_number"]
#         pages = sorted(item["pages"])

#         if cn not in containers:
#             containers[cn] = {
#                 "container_number": cn,
#                 "zip_name": zip_name,
#                 "invoice": None,
#                 "bill_of_lading": None,
#                 "packing_list": None,
#                 "phytosanitary_certificate": None,
#                 "export_certificate": None,
#                 "others": []
#             }

#         entry = {
#             "pdf_name": item["pdf_name"],
#             "zip_name": zip_name,
#             "page_start_number": pages[0],
#             "page_end_number": pages[-1]
#         }

#         doc_type = item["document_type"]

#         if doc_type in section_map:
#             containers[cn][section_map[doc_type]] = entry
#         else:
#             containers[cn]["others"].append({
#                 "document_name": doc_type,
#                 **entry
#             })

#     return list(containers.values())


# # =========================================================
# # PROCESS EMAIL (ZIP ISOLATION)
# # =========================================================
# async def process_email_file(email_payload: dict, db):
#     subject = email_payload.get("subject", "")
#     body = email_payload.get("body", "")
#     pdf_files = email_payload.get("pdf_files", [])

#     if not pdf_files:
#         return {"status": "no_pdfs"}

#     zip_groups = defaultdict(list)
#     for pdf in pdf_files:
#         zip_name = pdf.get("zip_name") or "NO_ZIP"
#         zip_groups[zip_name].append(pdf)

#     final_containers = []

#     for zip_name, zip_pdfs in zip_groups.items():
#         result = await process_single_zip(
#             zip_name=zip_name,
#             pdf_files=zip_pdfs,
#             subject=subject,
#             body=body
#         )
#         final_containers.extend(result)

#     return {
#         "status": "success",
#         "containers": final_containers
#     }
import io
import json
import re
from typing import Dict, List
from collections import defaultdict

from PyPDF2 import PdfReader, PdfMerger
from Services.extract_with_llm import extract_with_gemini


# =========================================================
# SAFE JSON PARSER
# =========================================================
def safe_json_load(raw_output: str) -> dict:
    if not raw_output:
        raise ValueError("Empty response from model")

    cleaned = raw_output.strip()
    cleaned = cleaned.replace("```json", "").replace("```", "").strip()

    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        raise ValueError("No JSON object found in model output")

    return json.loads(match.group(0))


# =========================================================
# MASTER PROMPT
# =========================================================
MASTER_PROMPT = """
SYSTEM ROLE:
You are an expert AI system for INTERNATIONAL SHIPPING DOCUMENT CLASSIFICATION.
Your highest priority is STRICT CONTAINER-WISE ACCURACY.
Never guess. Never infer without evidence.

==================================================
STAGE 1 — TEXT-ONLY ANALYSIS
==================================================
Email Subject:
{EMAIL_SUBJECT}

Email Body:
{EMAIL_BODY}

Attached PDF Filenames:
{PDF_FILE_NAMES}

==================================================
STAGE 2 — VISION-BASED ANALYSIS
==================================================
You will receive a MERGED PDF (ONLY PDFs FROM SAME ZIP).

Tasks per page:
1) Detect container number
2) Detect document type
3) Treat EACH PAGE independently

==================================================
ALLOWED DOCUMENT TYPES
==================================================
- INVOICE
- BILL_OF_LADING
- PACKING_LIST
- PHYTO_CERTIFICATE
- EXPORT_CERTIFICATE
- OTHER

==================================================
FINAL OUTPUT (JSON ONLY)
==================================================
{{
  "vision_results": [
    {{
      "merged_page_number": 1,
      "container_number": "MSKU1234567 | UNSURE",
      "document_type": "INVOICE | BILL_OF_LADING | PACKING_LIST | PHYTO_CERTIFICATE | EXPORT_CERTIFICATE | OTHER",
      "reason": "Visual evidence"
    }}
  ]
}}

STRICT:
- JSON ONLY
- NO explanations
"""


# =========================================================
# MERGE PDFs (ZIP-SCOPED)
# =========================================================
def merge_pdfs_with_index(pdf_files: List[Dict]):
    merger = PdfMerger()
    page_index = []
    merged_page = 1

    for pdf in pdf_files:
        reader = PdfReader(io.BytesIO(pdf["bytes"]))

        for i in range(len(reader.pages)):
            page_index.append({
                "merged_page": merged_page,
                "original_pdf": pdf["filename"],
                "original_page": i + 1,
                "zip_name": pdf.get("zip_name")
            })
            merged_page += 1

        merger.append(io.BytesIO(pdf["bytes"]))

    output = io.BytesIO()
    merger.write(output)
    merger.close()

    return output.getvalue(), page_index


# =========================================================
# NORMALIZE CONTAINERS (🔥 CORE FIX)
# =========================================================
def normalize_containers(containers: dict, pdf_files: list):
    """
    Rule A: ZIP has multiple PDFs → SINGLE container
    Rule B: ZIP has one PDF → allow multi-container
    """

    real_containers = [
        c for c in containers.keys()
        if c and c.upper() != "UNSURE"
    ]

    # 🔹 MULTIPLE PDFs → FORCE SINGLE CONTAINER
    if len(pdf_files) > 1:
        target_cn = real_containers[0] if real_containers else "UNSURE"

        merged = None
        for data in containers.values():
            if merged is None:
                merged = data
                merged["container_number"] = target_cn
            else:
                for key in [
                    "invoice",
                    "bill_of_lading",
                    "packing_list",
                    "phytosanitary_certificate",
                    "export_certificate"
                ]:
                    if data[key] and not merged[key]:
                        merged[key] = data[key]

                merged["others"].extend(data["others"])

        return [merged]

    # 🔹 SINGLE PDF → MULTI CONTAINER POSSIBLE
    if real_containers:
        return [containers[c] for c in real_containers]

    return list(containers.values())


# =========================================================
# PROCESS SINGLE ZIP
# =========================================================
async def process_single_zip(zip_name, pdf_files, subject, body):
    merged_pdf, page_index = merge_pdfs_with_index(pdf_files)

    prompt = MASTER_PROMPT.format(
        EMAIL_SUBJECT=subject,
        EMAIL_BODY=body,
        PDF_FILE_NAMES=[p["filename"] for p in pdf_files]
    )

    raw_output = await extract_with_gemini(
        prompt=prompt,
        file_bytes=merged_pdf
    )

    response = safe_json_load(raw_output)
    vision_results = response.get("vision_results", [])

    if not vision_results:
        return []

    page_lookup = {p["merged_page"]: p for p in page_index}

    # --------------------------------------------
    # PAGE BUCKET
    # --------------------------------------------
    page_bucket = {}

    for page in vision_results:
        merged_page = page["merged_page_number"]
        container_no = page["container_number"]
        doc_type = page["document_type"]

        original = page_lookup.get(merged_page)
        if not original:
            continue

        key = (
            container_no,
            doc_type,
            original["original_pdf"]
        )

        if key not in page_bucket:
            page_bucket[key] = {
                "container_number": container_no,
                "document_type": doc_type,
                "pdf_name": original["original_pdf"],
                "zip_name": zip_name,
                "pages": []
            }

        page_bucket[key]["pages"].append(original["original_page"])

    # --------------------------------------------
    # CONTAINER AGGREGATION
    # --------------------------------------------
    containers = {}

    section_map = {
        "INVOICE": "invoice",
        "BILL_OF_LADING": "bill_of_lading",
        "PACKING_LIST": "packing_list",
        "PHYTO_CERTIFICATE": "phytosanitary_certificate",
        "EXPORT_CERTIFICATE": "export_certificate"
    }

    for item in page_bucket.values():
        cn = item["container_number"]
        pages = sorted(item["pages"])

        if cn not in containers:
            containers[cn] = {
                "container_number": cn,
                "zip_name": zip_name,
                "invoice": None,
                "bill_of_lading": None,
                "packing_list": None,
                "phytosanitary_certificate": None,
                "export_certificate": None,
                "others": []
            }

        entry = {
            "pdf_name": item["pdf_name"],
            "zip_name": zip_name,
            "page_start_number": pages[0],
            "page_end_number": pages[-1]
        }

        doc_type = item["document_type"]

        if doc_type in section_map:
            containers[cn][section_map[doc_type]] = entry
        else:
            containers[cn]["others"].append({
                "document_name": doc_type,
                **entry
            })

    # 🔥 APPLY BUSINESS RULES HERE
    return normalize_containers(containers, pdf_files)


# =========================================================
# PROCESS EMAIL (ZIP ISOLATION)
# =========================================================
async def process_email_file(email_payload: dict, db):
    subject = email_payload.get("subject", "")
    body = email_payload.get("body", "")
    pdf_files = email_payload.get("pdf_files", [])

    if not pdf_files:
        return {"status": "no_pdfs"}

    zip_groups = defaultdict(list)
    for pdf in pdf_files:
        zip_name = pdf.get("zip_name") or "NO_ZIP"
        zip_groups[zip_name].append(pdf)

    final_containers = []

    for zip_name, zip_pdfs in zip_groups.items():
        result = await process_single_zip(
            zip_name=zip_name,
            pdf_files=zip_pdfs,
            subject=subject,
            body=body
        )
        final_containers.extend(result)

    return {
        "status": "success",
        "containers": final_containers
    }
