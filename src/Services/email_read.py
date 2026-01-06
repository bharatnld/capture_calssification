import streamlit as st
import email
from email import policy
from email.parser import BytesParser
import zipfile
import io


def parse_eml(eml_bytes: bytes):
    msg = BytesParser(policy=policy.default).parsebytes(eml_bytes)

    # -------- HEADERS --------
    subject = msg.get("Subject", "")
    sender = msg.get("From", "")
    receiver = msg.get("To", "")
    date = msg.get("Date", "")

    # -------- BODY --------
    body = ""
    for part in msg.walk():
        if part.get_content_type() == "text/plain" and part.get_content_disposition() is None:
            payload = part.get_payload(decode=True)
            if payload:
                body += payload.decode("utf-8", errors="ignore")

    # -------- ATTACHMENTS --------
    pdf_files = []

    for part in msg.walk():
        if part.get_content_disposition() == "attachment":
            filename = part.get_filename()
            file_bytes = part.get_payload(decode=True)

            if not filename:
                continue

            filename_lower = filename.lower()

            # PDF attachment
            if filename_lower.endswith(".pdf"):
                pdf_files.append({
                    "filename": filename,
                    "source": "direct pdf",
                    "bytes": file_bytes
                })

            # ZIP attachment
            elif filename_lower.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
                    for name in z.namelist():
                        if name.lower().endswith(".pdf"):
                            pdf_files.append({
                                "filename": name,
                                "source": f"zip → {filename}",
                                "bytes": z.read(name)
                            })

    return {
        "subject": subject,
        "from": sender,
        "to": receiver,
        "date": date,
        "body": body.strip(),
        "pdf_files": pdf_files
    }


# ================= STREAMLIT UI =================

st.set_page_config(page_title="EML Reader", layout="wide")
st.title("📧 Outlook .EML Reader (PDF Extractor)")

uploaded_file = st.file_uploader(
    "Upload Outlook .eml file",
    type=["eml"]
)

if uploaded_file:
    eml_bytes = uploaded_file.read()
    result = parse_eml(eml_bytes)

    # -------- EMAIL INFO --------
    st.subheader("📌 Email Details")

    st.markdown(f"**Subject:** {result['subject']}")
    st.markdown(f"**From:** {result['from']}")
    st.markdown(f"**To:** {result['to']}")
    st.markdown(f"**Date:** {result['date']}")

    # -------- BODY --------
    st.subheader("📝 Email Body")
    st.text_area(
        "Body",
        result["body"],
        height=250
    )

    # -------- PDF ATTACHMENTS --------
    st.subheader("📄 PDF Attachments")

    if not result["pdf_files"]:
        st.warning("No PDF files found in this email.")
    else:
        for idx, pdf in enumerate(result["pdf_files"], start=1):
            with st.expander(f"{idx}. {pdf['filename']}  ({pdf['source']})"):
                st.download_button(
                    label="⬇️ Download PDF",
                    data=pdf["bytes"],
                    file_name=pdf["filename"],
                    mime="application/pdf"
                )
