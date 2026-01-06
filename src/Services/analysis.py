import streamlit as st
import requests
import pandas as pd

st.set_page_config(layout="wide")
st.title("📦 Container Document Page Analysis")

API_URL = "http://127.0.0.1:4000/api/process/classification"

# -----------------------------
# PDF UPLOAD
# -----------------------------
uploaded_pdf = st.file_uploader(
    "Upload Merged PDF",
    type=["pdf"]
)

if uploaded_pdf:
    st.success(f"Uploaded: {uploaded_pdf.name}")

    if st.button("Process PDF"):
        with st.spinner("Uploading PDF & Processing..."):
            files = {
                "file": (uploaded_pdf.name, uploaded_pdf, "application/pdf")
            }

            response = requests.post(API_URL, files=files)

        if response.status_code != 200:
            st.error("API failed")
            st.stop()

        res = response.json()

        # -----------------------------
        # SAFE EXTRACTION
        # -----------------------------
        containers = (
            res.get("data", {})
               .get("extracted_data", {})
               .get("gpt_extraction_output", {})
               .get("containers", [])
        )

        if not containers:
            st.warning("No containers found")
            st.stop()

        # -----------------------------
        # TOTAL CONTAINERS
        # -----------------------------
        st.metric("Total Containers", len(containers))

        # -----------------------------
        # NORMALIZE DATA
        # -----------------------------
        rows = []

        for c in containers:
            container_no = c["container_number"]

            for doc_name in [
                "invoice",
                "bill_of_lading",
                "packing_list",
                "Phytosanitry_certificate",
                "Export_certificate"
            ]:
                doc = c.get(doc_name)
                if doc and doc.get("page_start_number"):
                    rows.append({
                        "Container": container_no,
                        "Document": doc_name,
                        "Start Page": int(doc["page_start_number"]),
                        "End Page": int(doc["page_end_number"])
                    })

            for other in c.get("others", []):
                rows.append({
                    "Container": container_no,
                    "Document": other["document_name"],
                    "Start Page": int(other["startpagedocuments"]),
                    "End Page": int(other["endpagedocuments"])
                })

        df = pd.DataFrame(rows)

        # -----------------------------
        # CONTAINER-WISE VIEW
        # -----------------------------
        st.subheader("📦 Container-wise Documents")
        st.dataframe(df, use_container_width=True)

        # -----------------------------
        # CONTAINER FILTER
        # -----------------------------
        st.subheader("🔍 View Single Container")
        selected_container = st.selectbox(
            "Select Container",
            df["Container"].unique()
        )

        st.dataframe(
            df[df["Container"] == selected_container],
            use_container_width=True
        )

        # -----------------------------
        # EXPAND PAGE RANGES
        # -----------------------------
        page_rows = []

        for _, r in df.iterrows():
            for p in range(r["Start Page"], r["End Page"] + 1):
                page_rows.append({
                    "Page": p,
                    "Container": r["Container"],
                    "Document": r["Document"]
                })

        pages_df = pd.DataFrame(page_rows)

        # -----------------------------
        # COMMON PAGES
        # -----------------------------
        common_pages = (
            pages_df
            .groupby("Page")
            .agg(
                Containers=("Container", lambda x: list(sorted(set(x)))),
                Documents=("Document", lambda x: list(sorted(set(x)))),
                Container_Count=("Container", "nunique")
            )
            .reset_index()
        )

        common_pages = common_pages[common_pages["Container_Count"] > 1]

        # -----------------------------
        # DISPLAY COMMON PAGES
        # -----------------------------
        st.subheader("📄 Common Pages Across Containers")
        st.dataframe(common_pages, use_container_width=True)

        st.success("Processing Completed ✅")
