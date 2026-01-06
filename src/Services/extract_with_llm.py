# from google import genai
# from google.genai import types
# import pathlib
# import asyncio
# import os
# from dotenv import load_dotenv

# load_dotenv()
# api_key = os.getenv("GEMINI_API_KEY")
# client = genai.Client(api_key=api_key)

# async def extract_with_gemini(prompt: str) -> str:
#     """
#     Extract structured JSON or text from a document using Gemini.
    
#     Args:
#         prompt (str): Instruction/schema prompt
#         file_path (str, optional): Path to a PDF/image file to include in the request
    
#     Returns:
#         str: Raw Gemini response text
#     """
#     contents = [prompt]

    

#     # Run in thread to avoid blocking FastAPI event loop
#     response = await asyncio.to_thread(
#         client.models.generate_content,
#         model="gemini-2.5-flash",
#         contents=contents,
#     )

#     return response.text.strip() if response.text else ""


from google import genai
from google.genai import types
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

async def extract_with_gemini(prompt: str, file_bytes: bytes = None) -> str:
    contents = [prompt]

    if file_bytes:
        contents.insert(0, types.Part.from_bytes(
            data=file_bytes,
            mime_type="application/pdf"
        ))

    response = await asyncio.to_thread(
        client.models.generate_content,
        model="gemini-3-pro-preview",
        contents=contents,
    )

    return response.text.strip() if response.text else ""




# from google import genai
# from google.genai import types
# from pdf2image import convert_from_path
# from io import BytesIO
# import os
# import asyncio

# client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
# POPPLER_PATH = os.getenv("POPPLER_PATH")

# async def extract_pdf_pages_as_images(prompt: str, pdf_path: str):
#     # Convert PDF → images
#     images = convert_from_path(pdf_path, poppler_path=POPPLER_PATH)

#     all_outputs = []   # store each page’s LLM result

#     for page_num, img in enumerate(images, start=1):
#         buffer = BytesIO()
#         img.save(buffer, format="PNG")
#         img_bytes = buffer.getvalue()

#         contents = [
#             types.Part.from_bytes(
#                 data=img_bytes,
#                 mime_type="image/png"
#             ),
#             prompt
#         ]

#         response = await asyncio.to_thread(
#             client.models.generate_content,
#             model="gemini-2.5-flash",
#             contents=contents,
#         )

#         all_outputs.append(response.text.strip())

#     # Merge all page text responses into one string → model will parse entire PDF
#     return "\n".join(all_outputs)

    
# from google import genai
# from google.genai import types

# client = genai.Client()

# async def extract_with_gemini(prompt, page_bytes):
#     part = types.Part.from_bytes(
#         data=page_bytes,
#         mime_type="image/jpeg"
#     )

#     response = client.models.generate_content(
#         model="gemini-2.5-flash",
#         contents=[part, prompt]
#     )

#     return response.text
