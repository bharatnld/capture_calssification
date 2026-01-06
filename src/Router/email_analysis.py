# # from fastapi import APIRouter, UploadFile, File, HTTPException
# # from fastapi.responses import JSONResponse
# # from email import policy
# # from email.parser import BytesParser
# # import zipfile
# # import io

# # router = APIRouter(prefix="/email", tags=["Email"])

# # @router.post("/ingest")
# # async def ingest_eml(file: UploadFile = File(...)):

# #     if not file.filename.lower().endswith(".eml"):
# #         raise HTTPException(status_code=400, detail="Only .eml files allowed")

# #     raw_bytes = await file.read()
# #     msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)

# #     subject = msg.get("subject", "")
# #     body = ""

# #     if msg.is_multipart():
# #         for part in msg.walk():
# #             if part.get_content_type() == "text/plain":
# #                 body = part.get_content()
# #                 break
# #     else:
# #         body = msg.get_content()

# #     pdf_files = []

# #     for part in msg.iter_attachments():
# #         filename = part.get_filename()
# #         content = part.get_payload(decode=True)

# #         if not filename:
# #             continue

# #         if filename.lower().endswith(".pdf"):
# #             pdf_files.append({
# #                 "filename": filename,
# #                 "bytes_size": len(content)
# #             })

# #         elif filename.lower().endswith(".zip"):
# #             with zipfile.ZipFile(io.BytesIO(content)) as z:
# #                 for name in z.namelist():
# #                     if name.lower().endswith(".pdf"):
# #                         pdf_files.append({
# #                             "filename": name,
# #                             "bytes_size": len(z.read(name))
# #                         })

# #     return JSONResponse(
# #         content={
# #             "subject": subject,
# #             "body": body,
# #             "pdf_count": len(pdf_files),
# #             "pdf_files": pdf_files
# #         }
# #     )





# from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
# from fastapi.responses import JSONResponse
# from email import policy
# from email.parser import BytesParser
# import zipfile, io

# from Services.process_email_file import process_email_file
# from Database.postgres_db import get_db
# from sqlalchemy.orm import Session

# router = APIRouter(prefix="/email", tags=["Email"])


# @router.post("/ingest")
# async def ingest_eml(
#     file: UploadFile = File(...),
#     db: Session = Depends(get_db)
# ):
#     if not file.filename.lower().endswith(".eml"):
#         raise HTTPException(status_code=400, detail="Only .eml allowed")

#     raw_bytes = await file.read()
#     msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)

#     # 🔹 1️⃣ SUBJECT
#     subject = msg.get("subject", "")

#     # 🔹 2️⃣ BODY
#     body = ""
#     if msg.is_multipart():
#         for part in msg.walk():
#             if part.get_content_type() == "text/plain":
#                 body = part.get_content()
#                 break
#     else:
#         body = msg.get_content()

#     # 🔹 3️⃣ ATTACHMENTS (PDF + ZIP→PDF)
#     pdf_files = []

#     for part in msg.iter_attachments():
#         fname = part.get_filename()
#         content = part.get_payload(decode=True)

#         if not fname:
#             continue

#         # Case 1: Direct PDF attachment
#         if fname.lower().endswith(".pdf"):
#             pdf_files.append({
#                 "filename": fname,
#                 "bytes": content,
#                 "zip_name": None   # ✅ explicitly no zip
#             })

#         # Case 2: ZIP containing PDFs
#         elif fname.lower().endswith(".zip"):
#             with zipfile.ZipFile(io.BytesIO(content)) as z:
#                 for name in z.namelist():
#                     if name.lower().endswith(".pdf"):
#                         pdf_files.append({
#                             "filename": name,
#                             "bytes": z.read(name),
#                             "zip_name": fname   # ✅ preserve source zip
#                         })

#     # 🔹 4️⃣ BUILD EMAIL PAYLOAD (IMPORTANT)
#     email_payload = {
#         "subject": subject,
#         "body": body,
#         "pdf_files": pdf_files
#     }

#     # 🔹 5️⃣ SEND TO PROCESS FUNCTION
#     result = await process_email_file(
#         email_payload=email_payload,
#         db=db
#     )

#     return JSONResponse(content=result)







from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse
from email import policy
from email.parser import BytesParser
import zipfile, io
from collections import defaultdict

from Services.process_email_file import process_email_file
from Services.process_file import process_image_file
from Database.postgres_db import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/email", tags=["Email"])


@router.post("/ingest")
async def ingest_eml(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    if not file.filename.lower().endswith(".eml"):
        raise HTTPException(status_code=400, detail="Only .eml allowed")

    raw_bytes = await file.read()
    msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)

    # 1️⃣ SUBJECT
    subject = msg.get("subject", "")

    # 2️⃣ BODY
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_content()
                break
    else:
        body = msg.get_content()

    # 3️⃣ COLLECT PDFs
    pdf_files = []

    for part in msg.iter_attachments():
        fname = part.get_filename()
        content = part.get_payload(decode=True)

        if not fname:
            continue

        # Direct PDF
        if fname.lower().endswith(".pdf"):
            pdf_files.append({
                "filename": fname,
                "bytes": content,
                "zip_name": None
            })

        # ZIP → PDFs
        elif fname.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                for name in z.namelist():
                    if name.lower().endswith(".pdf"):
                        pdf_files.append({
                            "filename": name,
                            "bytes": z.read(name),
                            "zip_name": fname
                        })

    if not pdf_files:
        return JSONResponse(content={"status": "no_pdfs"})

    # 4️⃣ GROUP BY ZIP
    zip_groups = defaultdict(list)
    for pdf in pdf_files:
        zip_key = pdf["zip_name"] or "NO_ZIP"
        zip_groups[zip_key].append(pdf)

    final_results = []

    # 5️⃣ HYBRID DISPATCH LOGIC
    for zip_name, zip_pdfs in zip_groups.items():

        # 🔥 CASE 1: ZIP has ONLY ONE PDF → MULTI CONTAINER MODE
        if len(zip_pdfs) == 1:
            pdf = zip_pdfs[0]

            result = await process_image_file(
                file_bytes=pdf["bytes"],
                filename=pdf["filename"],
                db=db
            )

            final_results.append({
                "zip_name": zip_name,
                "mode": "MULTI_CONTAINER",
                "result": result
            })

        # 🔥 CASE 2: ZIP has MULTIPLE PDFs → SINGLE CONTAINER MODE
        else:
            email_payload = {
                "subject": subject,
                "body": body,
                "pdf_files": zip_pdfs
            }

            result = await process_email_file(
                email_payload=email_payload,
                db=db
            )

            final_results.append({
                "zip_name": zip_name,
                "mode": "SINGLE_CONTAINER",
                "result": result
            })

    return JSONResponse(content={
        "status": "success",
        "results": final_results
    })
