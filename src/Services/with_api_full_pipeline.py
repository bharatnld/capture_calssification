import streamlit as st
import pytesseract
from pdf2image import convert_from_bytes
from dotenv import load_dotenv
import tiktoken
import os
import json
import requests
import pandas as pd


import openpyxl
from openpyxl import Workbook
import datetime

HISTORY_FILE = "results_history.xlsx"

def save_to_excel(pdf_name, full_time, page_time, full_cost, page_cost, combined_avg_acc, page_avg_acc):
    
    if not os.path.exists(HISTORY_FILE):
        wb = Workbook()
        ws = wb.active
        ws.title = "History"

        ws.append([
            "Timestamp", "PDF Name",
            "Full Time (s)", "Page Time (s)",
            "Full Cost ($)", "Page Cost ($)",
            "Combined Accuracy %", "Page Accuracy %"
        ])

        wb.save(HISTORY_FILE)

    wb = openpyxl.load_workbook(HISTORY_FILE)
    ws = wb["History"]

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ws.append([
        timestamp, pdf_name,
        full_time, page_time,
        full_cost, page_cost,
        combined_avg_acc, page_avg_acc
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
# Accuracy Helpers
# ---------------------------------------------
def normalize_container(name):
    if name:
        return name.replace(" ", "").upper()
    return name

def extract_pages(container):
    pages_set = set()

    def safe_int(v):
        try:
            return int(v)
        except:
            return None

    for k, val in container.items():
        if isinstance(val, dict):
            s = safe_int(val.get("page_start_number"))
            e = safe_int(val.get("page_end_number"))
            if s is not None and e is not None:
                pages_set.update(range(s, e + 1))

    # for "others" section
    if "others" in container and container["others"]:
        for other in container["others"]:
            s = safe_int(other.get("startpagedocuments"))
            e = safe_int(other.get("endpagedocuments"))
            if s is not None and e is not None:
                pages_set.update(range(s, e + 1))

    return sorted(list(pages_set))

def calc_accuracy(gt_pages, pred_pages):
    gt = set(gt_pages)
    pr = set(pred_pages)
    correct = len(gt & pr)
    missing = sorted(list(gt - pr))
    extra = sorted(list(pr - gt))
    accuracy = (correct / len(gt) * 100) if gt else 0
    return accuracy, correct, missing, extra


# ============================================================
# MAIN UI
# ============================================================
st.title("📘 PDF Evaluation Dashboard (Time + Accuracy + Cost)")

# Upload PDF (once for all tabs)
uploaded_pdf = st.file_uploader("Upload PDF", type=["pdf"])

if uploaded_pdf:
    st.session_state.pop("accuracy_rows", None)
    st.session_state.pop("combined_avg", None)
    st.session_state.pop("page_avg", None)
    pdf_bytes = uploaded_pdf.read()
    files = {"file": ("uploaded.pdf", pdf_bytes, "application/pdf")}

    # ============================================================
    # CALL BOTH APIs AUTOMATICALLY
    # ============================================================
    if st.button("Run Both APIs (Full + Page-by-Page)"):

        # FULL PDF API
        try:
            full_res = requests.post(
                "http://127.0.0.1:4000/api/process/classification",
                files=files, timeout=120
            )
            st.session_state["combined_json"] = full_res.json()
        except Exception as e:
            st.error(f"Full PDF API Failed: {e}")

        # PAGE BY PAGE API
        try:
            page_res = requests.post(
                "http://127.0.0.1:8000/process/unordered-split",
                files=files, timeout=None
            )
            st.session_state["pageby_json"] = page_res.json()
        except Exception as e:
            st.error(f"Page-by-Page API Failed: {e}")

# ============================================================
# SHOW BOTH API RAW JSON OUTPUTS
# ============================================================

if "combined_json" in st.session_state or "pageby_json" in st.session_state:

    st.subheader("📦 API Outputs")

    # FULL API JSON
    if st.session_state.get("combined_json") is not None:
        with st.expander("📄 Full PDF API Output (combined_json)", expanded=False):
            st.json(st.session_state["combined_json"])
    else:
        st.warning("Full PDF API JSON not available.")

    # PAGE BY PAGE JSON
    if st.session_state.get("pageby_json") is not None:
        with st.expander("📄 Page-by-Page API Output (pageby_json)", expanded=False):
            st.json(st.session_state["pageby_json"])
    else:
        st.warning("Page-by-Page API JSON not available.")


# CREATE 3 TABS
tab_time, tab_accuracy, tab_cost = st.tabs([
    "⏱ Time Comparison",
    "📊 Accuracy Comparison",
    "💰 Cost Comparison"
])

# ============================================================
# TAB 1 → TIME COMPARISON
# ============================================================
with tab_time:
    st.header("⏱ Full PDF vs Page-by-Page Time")

    if "combined_json" in st.session_state and "pageby_json" in st.session_state:
        combined = st.session_state["combined_json"]
        pageby = st.session_state["pageby_json"]

        full_time = combined["data"]["properties"].get("processing_time_sec", 0)
        page_time = pageby.get("total_time_seconds", 0)

        st.write(f"**Full PDF Time:** {full_time:.2f} sec")
        st.write(f"**Page-by-Page Time:** {page_time:.2f} sec")

        st.bar_chart({"Full PDF": full_time, "Page-by-Page": page_time})
    else:
        st.info("Run APIs first.")

# ============================================================
# TAB 2 → ACCURACY
# ============================================================
with tab_accuracy:
    st.header("📊 Accuracy Comparison")

    gt_file = st.file_uploader("Upload Ground Truth JSON", type="json")

    if gt_file and "combined_json" in st.session_state and "pageby_json" in st.session_state:
        ground_truth = json.load(gt_file)
        combined = st.session_state["combined_json"]
        pageby = st.session_state["pageby_json"]

        gt_map = {
            normalize_container(c["container_number"]): set(extract_pages(c))
            for c in ground_truth["containers"]
        }

        combined_map = {
            normalize_container(c["container_number"]): set(extract_pages(c))
            for c in combined["data"]["extracted_data"]["gpt_extraction_output"]["containers"]
        }

        pageby_map = {
            normalize_container(s["container"]): set(s["pages"])
            for s in pageby["splits"]
        }

        rows = []
        for cont in gt_map:
            gt_p = gt_map[cont]
            comb_p = combined_map.get(cont, set())
            page_p = pageby_map.get(cont, set())

            acc_comb, _, miss_comb, _ = calc_accuracy(gt_p, comb_p)
            acc_page, _, miss_page, _ = calc_accuracy(gt_p, page_p)

            rows.append({
                "Container": cont,
                "GT Pages": list(gt_p),
                "Combined Pages": list(comb_p),
                "Page-by-Page Pages": list(page_p),
                "Combined Accuracy %": round(acc_comb, 2),
                "Page Accuracy %": round(acc_page, 2),
                "Combined Missing": miss_comb,
                "Page Missing": miss_page
            })
        combined_avg = sum(r["Combined Accuracy %"] for r in rows) / len(rows)
        page_avg = sum(r["Page Accuracy %"] for r in rows) / len(rows)

        st.session_state["combined_avg"] = round(combined_avg, 2)
        st.session_state["page_avg"] = round(page_avg, 2)
        st.session_state["accuracy_rows"] = rows
        
        st.dataframe(pd.DataFrame(rows))

# ============================================================
# TAB 3 → COST COMPARISON
# ============================================================
with tab_cost:
    st.header("💰 Cost Comparison")

    if uploaded_pdf:
        pages = extract_text_from_pdf(pdf_bytes)
        if not pages:
            st.error("OCR Failed.")
            st.stop()

        st.success(f"OCR Completed — {len(pages)} pages detected")

        FULL_PROMPT = 1200
        FULL_OUTPUT = 500

        PAGE_PROMPT = 1000
        PAGE_OUTPUT = 200

        # ----- Full PDF Cost -----
        full_text = "\n".join(pages)
        full_tokens = count_tokens(full_text)
        full_input = full_tokens + FULL_PROMPT
        full_output = FULL_OUTPUT
        full_cost, _, _ = calculate_cost(full_input, full_output)

        st.subheader("📘 Full PDF (Single Call)")
        st.write(f"PDF Tokens: {full_tokens}")
        st.write(f"Cost = ${full_cost:.6f}")

        # ----- Page-by-Page -----
        total_page_cost = 0
        total_input = 0
        total_output = 0

        for pg in pages:
            tok = count_tokens(pg)
            inp = tok + PAGE_PROMPT
            out = PAGE_OUTPUT
            cost, _, _ = calculate_cost(inp, out)

            total_page_cost += cost
            total_input += inp
            total_output += out

        st.subheader("📄 Page-by-Page Summary")
        st.write(f"Total Cost = ${total_page_cost:.6f}")

        # ----- Final Comparison -----
        st.subheader("🏁 Final Comparison")
        if full_cost < total_page_cost:
            st.success("Full PDF is cheaper")
        else:
            st.warning("Page-by-page is cheaper")

# =============================
# # SAVE HISTORY (EXCEL)
# =============================
if "accuracy_rows" in st.session_state:
    if st.button("💾 Save Report to Excel"):
        try:
            save_to_excel(
                pdf_name=uploaded_pdf.name,
                full_time=st.session_state.get("combined_json", {}).get("data", {}).get("properties", {}).get("processing_time_sec", 0),
                page_time=st.session_state.get("pageby_json", {}).get("total_time_seconds", 0),
                full_cost=full_cost,
                page_cost=total_page_cost,
                combined_avg_acc=st.session_state["combined_avg"],
                page_avg_acc=st.session_state["page_avg"]
            )
            st.success(f"Saved successfully → {HISTORY_FILE}")
        except Exception as e:
            st.error(f"Excel Save Error: {e}")
else:
    st.info("Accuracy not calculated yet — upload Ground Truth in Accuracy Tab.")


    


