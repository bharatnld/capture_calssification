import streamlit as st
import email
from email import policy
from email.parser import BytesParser
import zipfile
import io
import re


# ---------------- CONFIG ----------------
CONTAINER_REGEX = r"\b[A-Z]{4}\d{7}\b"


def extract_containers(text: str):
    if not text:
        return []
    return list(set(re.findall(CONTAINER_REGEX, text)))


def detect_document_type(filename: str):
    name = filename.lower()
    if "invoice" in name:
        return "Invoice"
    if "bl" in name or "bill" in name:
        return "Bill of Lading"
    if "packing" in name:
        return "Packing List"
    if "phyto" in name:
        return "Phytosanitary Certificate"
    if "export" in name:
        return "Export Certificate"
    return "Other"


def parse_eml(eml_bytes: bytes):
    msg = BytesParser(policy=policy.default).parsebytes(eml_bytes)

    subject = msg.get("Subject", "")
    body = ""

    # -------- BODY --------
    for part in msg.walk():
        if part.get_content_type() == "text/plain" and part.get_content_disposition() is None:
            payload = part.get_payload(decode=True)
            if payload:
                body += payload.decode("utf-8", errors="ignore")

    containers = set()
    containers.update(extract_containers(subject))
    containers.update(extract_containers(body))

    documents = []

    # -------- ATTACHMENTS --------
    for part in msg.walk():
        if part.get_content_disposition() == "attachment":
            filename = part.get_filename()
            if not filename:
                continue

            file_bytes = part.get_payload(decode=True)
            filename_lower = filename.lower()

            # ---- DIRECT PDF ----
            if filename_lower.endswith(".pdf"):
                containers.update(extract_containers(filename))
                documents.append({
                    "filename": filename,
                    "document_type": detect_document_type(filename),
                    "containers": extract_containers(filename),
                    "source": "email"
                })

            # ---- ZIP ----
            elif filename_lower.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
                    for inner_name in z.namelist():
                        if inner_name.lower().endswith(".pdf"):
                            containers.update(extract_containers(inner_name))
                            documents.append({
                                "filename": inner_name,
                                "document_type": detect_document_type(inner_name),
                                "containers": extract_containers(inner_name),
                                "source": f"zip → {filename}"
                            })

    return {
        "subject": subject,
        "body": body.strip(),
        "containers": sorted(containers),
        "documents": documents
    }


# ================= STREAMLIT UI =================

st.set_page_config(page_title="EML ZIP-aware Classifier", layout="wide")
st.title("📧 EML → Subject-First Document Classifier (ZIP Supported)")

uploaded = st.file_uploader("Upload Outlook .eml file", type=["eml"])

if uploaded:
    eml_bytes = uploaded.read()
    result = parse_eml(eml_bytes)

    # -------- SUBJECT --------
    st.subheader("📌 Email Subject")
    st.code(result["subject"], language="text")

    # -------- BODY --------
    st.subheader("📝 Email Body")
    st.text_area("Body", result["body"], height=220)

    # -------- CONTAINERS --------
    st.subheader("📦 Detected Container Numbers")

    if result["containers"]:
        st.success(", ".join(result["containers"]))
    else:
        st.warning("No container number found in subject / body / filenames")

    # -------- DOCUMENTS --------
    st.subheader("📄 Detected PDF Documents")

    if not result["documents"]:
        st.warning("No PDF documents found")
    else:
        for doc in result["documents"]:
            with st.expander(f"{doc['filename']}"):
                st.write(f"**Document Type:** {doc['document_type']}")
                st.write(f"**Source:** {doc['source']}")
                st.write(
                    f"**Container(s):** {', '.join(doc['containers']) if doc['containers'] else 'Not found'}"
                )
