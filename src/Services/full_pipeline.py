import streamlit as st
import pytesseract
from pdf2image import convert_from_bytes
from dotenv import load_dotenv
import tiktoken
import os
import json
import pandas as pd
import openpyxl
from openpyxl import Workbook
import datetime

HISTORY_FILE = "results_history.xlsx"

def save_to_excel(pdf_name, full_time, page_time, full_cost, page_cost, combined_accuracy, page_accuracy):
    # Create workbook if not exists
    if not os.path.exists(HISTORY_FILE):
        wb = Workbook()
        ws = wb.active
        ws.title = "History"

        ws.append([
            "Timestamp", "PDF Name",
            "Full Time (sec)", "Page Time (sec)",
            "Full Cost ($)", "Page Cost ($)",
            "Combined Accuracy %", "Page-by-Page Accuracy %"
        ])

        wb.save(HISTORY_FILE)

    wb = openpyxl.load_workbook(HISTORY_FILE)
    ws = wb["History"]

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ws.append([
        timestamp,
        pdf_name,
        full_time,
        page_time,
        full_cost,
        page_cost,
        combined_accuracy,
        page_accuracy
    ])

    wb.save(HISTORY_FILE)


# ---------------------------------------------
# ENV + PATHS
# ---------------------------------------------
load_dotenv()
POPPLER_PATH = os.getenv("POPPLER_PATH")
TESSERACT_PATH = os.getenv("TESSERACT_PATH")
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

# ---------------------------------------------
# GEMINI PRICING
# ---------------------------------------------
INPUT_COST_PER_1M = 0.30
OUTPUT_COST_PER_1M = 2.50

# ---------------------------------------------
# OCR FUNCTION
# ---------------------------------------------
def extract_text_from_pdf(file_bytes: bytes):
    try:
        images = convert_from_bytes(file_bytes, poppler_path=POPPLER_PATH)
        pages_text = []
        for img in images:
            text = pytesseract.image_to_string(img)
            pages_text.append(text)
        return pages_text
    except Exception as e:
        st.error(f"OCR Error: {e}")
        return []

# ---------------------------------------------
# TOKEN COUNTING
# ---------------------------------------------
def count_tokens(text: str) -> int:
    try:
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except:
        return len(text.split())

# ---------------------------------------------
# COST FORMULA
# ---------------------------------------------
def calculate_cost(input_tokens: int, output_tokens: int):
    input_cost = (input_tokens / 1_000_000) * INPUT_COST_PER_1M
    output_cost = (output_tokens / 1_000_000) * OUTPUT_COST_PER_1M
    return input_cost + output_cost, input_cost, output_cost

# ---------------------------------------------
# Accuracy JSON helpers
# ---------------------------------------------
def normalize_container(name):
    if name:
        return name.replace(" ", "").upper()
    return name

def extract_combined_pages(container):
    pages_set = set()
    for doc_type, val in container.items():
        if val is None or not isinstance(val, dict):
            continue
        start = val.get("page_start_number")
        end = val.get("page_end_number")
        if start is not None and end is not None:
            pages_set.update(range(start, end + 1))

    if "others" in container and container["others"]:
        for other in container["others"]:
            start = other.get("startpagedocuments")
            end = other.get("endpagedocuments")
            if start is not None and end is not None:
                pages_set.update(range(start, end + 1))
    return sorted(list(pages_set))

def calc_accuracy(gt_pages, pred_pages):
    gt_set = set(gt_pages)
    pred_set = set(pred_pages)
    correct = len(gt_set & pred_set)
    missing = sorted(list(gt_set - pred_set))
    extra = sorted(list(pred_set - gt_set))
    accuracy = (correct / len(gt_set) * 100) if len(gt_set) else 0
    return accuracy, correct, missing, extra


# ============================================================
# MAIN STREAMLIT UI
# ============================================================
st.title("📘 PDF Evaluation Dashboard (Time + Accuracy + Cost)")


# ------------------------------------------------------------
# CREATE 3 BIG TABS
# ------------------------------------------------------------
tab_time, tab_accuracy, tab_cost = st.tabs([
    "⏱ Time Comparison",
    "📊 Accuracy Comparison",
    "💰 Cost Comparison"
])

# =====================================================================
# TAB 1 → TIME COMPARISON
# =====================================================================
with tab_time:
    st.header("⏱ Time Comparison (Full PDF vs Page by Page)")

    combined_file = st.file_uploader("Upload Combined JSON (Full PDF Output)", type="json", key="time_combined")
    page_by_page_file = st.file_uploader("Upload Page-by-Page JSON", type="json", key="time_pageby")

    if combined_file and page_by_page_file:
        combined = json.load(combined_file)
        page_by_page = json.load(page_by_page_file)

        full_time = combined["data"]["properties"].get("processing_time_sec", 0)
        page_time = page_by_page.get("total_time_seconds", 0)

        st.write(f"**Full PDF Time:** {full_time:.2f} sec")
        st.write(f"**Page-by-Page Time:** {page_time:.2f} sec")

        st.bar_chart({
            "Full PDF": full_time,
            "Page-by-Page": page_time
        })
        st.session_state["full_time"] = full_time
        st.session_state["page_time"] = page_time
        st.session_state["pdf_name"] = combined_file.name


# =====================================================================
# TAB 2 → ACCURACY + PAGE COMPARISON
# =====================================================================
with tab_accuracy:
    st.header("📊 Accuracy + Page Match Comparison")

    gt_file = st.file_uploader("Upload Ground Truth JSON", type="json", key="acc_gt")
    combined_file = st.file_uploader("Upload Combined JSON", type="json", key="acc_combined")
    page_by_page_file = st.file_uploader("Upload Page-by-Page JSON", type="json", key="acc_pageby")

    if gt_file and combined_file and page_by_page_file:

        ground_truth = json.load(gt_file)
        combined = json.load(combined_file)
        page_by_page = json.load(page_by_page_file)

        # Extract pages into sets
        combined_pages_map = {
            normalize_container(c["container_number"]): set(extract_combined_pages(c))
            for c in combined["data"]["extracted_data"]["gpt_extraction_output"]["containers"]
        }

        pageby_pages_map = {
            normalize_container(s["container"]): set(s["pages"])
            for s in page_by_page["splits"]
        }

        gt_map = {
            normalize_container(c["container_number"]): set(extract_combined_pages(c))
            for c in ground_truth["containers"]
        }

        def clean_common(data_map):
            try:
                common = set.intersection(*data_map.values())
                return {k: sorted(list(v - common)) for k, v in data_map.items()}
            except:
                return data_map

        combined_clean = clean_common(combined_pages_map)
        pageby_clean = clean_common(pageby_pages_map)
        gt_clean = clean_common(gt_map)

        # Build accuracy table
        rows = []
        for c in gt_clean:
            gt_pages = gt_clean[c]
            comb_pages = combined_clean.get(c, [])
            page_pages = pageby_clean.get(c, [])

            acc_comb, _, miss_comb, _ = calc_accuracy(gt_pages, comb_pages)
            acc_page, _, miss_page, _ = calc_accuracy(gt_pages, page_pages)

            rows.append({
                "Container": c,
                "GT Pages": list(gt_pages),
                "Combined Pages": list(comb_pages),
                "Page-by-Page Pages": list(page_pages),
                "Combined Accuracy %": round(acc_comb, 2),
                "Page-by-Page Accuracy %": round(acc_page, 2),
                "Combined Missing": miss_comb,
                "Page-by-Page Missing": miss_page
            })
        


        st.dataframe(pd.DataFrame(rows))

        # Overall accuracy
        total_gt = sum(len(v) for v in gt_clean.values())

        total_comb_correct = sum(
            len(set(gt_clean[c]) & set(combined_clean.get(c, [])))
            for c in gt_clean
        )

        total_page_correct = sum(
            len(set(gt_clean[c]) & set(pageby_clean.get(c, [])))
            for c in gt_clean
        )

        overall_combined = (total_comb_correct / total_gt * 100) if total_gt else 0
        overall_page = (total_page_correct / total_gt * 100) if total_gt else 0

        st.subheader("🏆 Overall Accuracy Summary")
        st.json({
            "Overall Combined Accuracy %": round(overall_combined, 2),
            "Overall Page-by-Page Accuracy %": round(overall_page, 2)
        })
        st.session_state["combined_accuracy"] = round(overall_combined, 2)
        st.session_state["page_accuracy"] = round(overall_page, 2)

# =====================================================================
# TAB 3 → COST COMPARISON
# =====================================================================
with tab_cost:
    st.header("💰 Cost Comparison (Full PDF vs Page-by-Page)")

    uploaded_file = st.file_uploader("Upload PDF", type=["pdf"], key="cost_pdf")

    if uploaded_file:
        pdf_bytes = uploaded_file.read()

        st.info("Extracting text via OCR...")
        pages = extract_text_from_pdf(pdf_bytes)

        if not pages:
            st.error("OCR Failed.")
            st.stop()

        st.success(f"OCR Completed! Total Pages: {len(pages)}")

        FULL_PROMPT = 1200
        FULL_OUTPUT = 500

        PAGE_PROMPT = 1000
        PAGE_OUTPUT = 200

        # FULL PDF
        full_text = "\n".join(pages)
        full_pdf_tokens = count_tokens(full_text)

        full_input_tokens = full_pdf_tokens + FULL_PROMPT
        full_output_tokens = FULL_OUTPUT

        full_cost, _, _ = calculate_cost(full_input_tokens, full_output_tokens)
        st.session_state["full_cost"] = full_cost
        st.subheader("📘 Full PDF (Single Call)")
        st.write(f"PDF Tokens: {full_pdf_tokens}")
        st.write(f"Total Input Tokens: {full_input_tokens}")
        st.write(f"Total Output Tokens: {full_output_tokens}")
        st.write(f"👉 Cost = **${full_cost:.6f}**")

        st.divider()

        # PAGE BY PAGE
        st.subheader("📄 Page-by-Page Cost Breakdown")
        total_page_cost = 0
        total_input_tokens = 0
        total_output_tokens = 0

        for i, text in enumerate(pages):
            tokens = count_tokens(text)
            inp = tokens + PAGE_PROMPT
            out = PAGE_OUTPUT

            cost, _, _ = calculate_cost(inp, out)

            total_page_cost += cost
            st.session_state["page_cost"] = total_page_cost
            total_input_tokens += inp
            total_output_tokens += out

            st.write(f"Page {i+1}: Input={inp}, Output={out}, Cost=${cost:.6f}")

        st.divider()
        st.subheader("📊 Page-by-Page Summary")
        st.write(f"Total Input Tokens: {total_input_tokens}")
        st.write(f"Total Output Tokens: {total_output_tokens}")
        st.write(f"👉 Total Cost = **${total_page_cost:.6f}**")

        st.divider()
        st.subheader("🏁 Final Cost Comparison")
        st.write(f"Full PDF Cost: ${full_cost:.6f}")
        st.write(f"Page-by-Page Cost: ${total_page_cost:.6f}")

        if full_cost < total_page_cost:
            st.success("✔ Full PDF is cheaper")
        else:
            st.warning("✔ Page-by-page is cheaper")
        st.session_state["pdf_name"] = uploaded_file.name


st.markdown("---")
st.subheader("💾 Save This Comparison to Excel")

if st.button("Save PDF Report"):
    try:
        pdf_name = st.session_state.get("pdf_name", "Unknown PDF")
        full_time = st.session_state.get("full_time", 0)
        page_time = st.session_state.get("page_time", 0)
        full_cost = st.session_state.get("full_cost", 0)
        page_cost = st.session_state.get("page_cost", 0)
        combined_accuracy = st.session_state.get("combined_accuracy", 0)
        page_accuracy = st.session_state.get("page_accuracy", 0)

        save_to_excel(
            pdf_name=pdf_name,
            full_time=full_time,
            page_time=page_time,
            full_cost=full_cost,
            page_cost=page_cost,
            combined_accuracy=combined_accuracy,
            page_accuracy=page_accuracy
        )

        st.success(f"Saved to {HISTORY_FILE}")

    except Exception as e:
        st.error(f"Error saving history: {e}")