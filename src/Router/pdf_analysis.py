from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from Services.process_file import process_image_file
from Database.postgres_db import get_db
import tempfile
import json
import os
 
router = APIRouter(prefix="/process")
 


# def load_schema(customer_name: str):
#     try:
#         schema_path = os.path.join("schemas", f"{customer_name}.json")
#         print(schema_path)
#         with open(schema_path, "r") as f:
#             return json.load(f)
#     except FileNotFoundError:
#         raise HTTPException(
#             status_code=400,
#             detail=f"Schema not found for customer: {customer_name}"
#         )
 
@router.post("/classification")
async def ocr_bytes(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    print("\n" + "=" * 60)
    print("STEP 1: API CALL RECEIVED → /process/OcrBytes")
    print(f"    → File: {file.filename}")
    print("=" * 60)

    file_bytes = await file.read()
    original_filename = file.filename

    result = await process_image_file(
        file_bytes=file_bytes,
        filename=original_filename,
        db=db
    )

    return JSONResponse(
        content={"message": f"File {original_filename} processed", "data": result}
    )



