import pytesseract
from pdf2image import convert_from_bytes
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

POPPLER_PATH=os.getenv('POPPLER_PATH')
TESSERACT_PATH=os.getenv('TESSERACT_PATH')
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

def _sync_extract(file_bytes: bytes):
    """
    Blocking synchronous function to perform OCR.
    """
    try:
        images = convert_from_bytes(file_bytes, poppler_path=POPPLER_PATH)
        text = "\n".join(pytesseract.image_to_string(img) for img in images)
        print("........)))) text ",text)
        return text, len(images)
    except Exception as e:
        print(f" [OCR Error] {e}")
        return "", 0

async def extract_text_from_bytes(file_bytes: bytes) -> tuple[str, int]:
    """
    Non-blocking wrapper for OCR extraction.
    """
    return await asyncio.to_thread(_sync_extract, file_bytes)