import re
import base64
import mimetypes
import os

from dotenv import load_dotenv


load_dotenv()


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class ResumeParserError(Exception):
    pass


def clean_text(text):
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    return text.strip()


def _get_int_env(name, default, minimum=None, maximum=None):
    try:
        value = int(os.getenv(name, default))
    except (TypeError, ValueError):
        value = default
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _friendly_openai_error(exc):
    message = str(exc)
    lowered = message.lower()
    if "insufficient_quota" in lowered or "quota" in lowered or "rate limit" in lowered:
        return "OpenAI OCR quota or billing limit reached. Check your OpenAI billing/credits, then try again."
    if "invalid_api_key" in lowered or "incorrect api key" in lowered or "unauthorized" in lowered:
        return "OpenAI API key is invalid. Update OPENAI_API_KEY in .env, then restart the app."
    return message


def _selected_ai_provider():
    provider = os.getenv("AI_PROVIDER", "auto").strip().lower()
    if provider in {"openai", "gemini"}:
        return provider
    if os.getenv("GEMINI_API_KEY", "").strip():
        return "gemini"
    return "openai"


def _friendly_gemini_error(exc):
    message = str(exc)
    lowered = message.lower()
    if "api_key" in lowered or "permission" in lowered or "unauthenticated" in lowered:
        return "Gemini API key is invalid or not allowed. Update GEMINI_API_KEY in .env, then restart the app."
    if "quota" in lowered or "rate limit" in lowered or "resource exhausted" in lowered:
        return "Gemini API quota or billing limit reached. Check your Google AI Studio/Cloud quota, then try again."
    return message


def _gemini_ocr_image(image_bytes, mime_type, label="image"):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ResumeParserError("Add GEMINI_API_KEY in .env to enable Gemini OCR for image resumes.")

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise ResumeParserError("Gemini support is not installed. Run pip install -r requirements.txt, then try again.") from exc

    model = os.getenv("GEMINI_OCR_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.6-flash")).strip() or "gemini-3.6-flash"
    prompt = (
        "Extract only the readable resume text from this image. "
        "Preserve names, headings, dates, emails, phone numbers, links, skills, and bullet text. "
        "Do not describe the image and do not add anything that is not visible."
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=[
                prompt,
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            ],
            config=types.GenerateContentConfig(temperature=0),
        )
    except Exception as exc:
        raise ResumeParserError(f"Gemini OCR could not read {label}: {_friendly_gemini_error(exc)}") from exc

    return clean_text(response.text or "")


def _openai_ocr_image(image_bytes, mime_type, label="image"):
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ResumeParserError(
            "This resume is an image. Add OPENAI_API_KEY in .env to enable AI OCR, or upload a text-based PDF/DOCX/TXT file."
        )

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise ResumeParserError("OpenAI support is not installed. Run pip install -r requirements.txt, then try again.") from exc

    model = os.getenv("OPENAI_OCR_MODEL", os.getenv("OPENAI_MODEL", "gpt-4o-mini")).strip() or "gpt-4o-mini"
    client = OpenAI(api_key=api_key)
    image_data = base64.b64encode(image_bytes).decode("ascii")

    try:
        response = client.responses.create(
            model=model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                "Extract only the readable resume text from this image. "
                                "Preserve names, headings, dates, emails, phone numbers, links, skills, and bullet text. "
                                "Do not describe the image and do not add anything that is not visible."
                            ),
                        },
                        {
                            "type": "input_image",
                            "image_url": f"data:{mime_type};base64,{image_data}",
                        },
                    ],
                }
            ],
            temperature=0,
        )
    except Exception as exc:
        raise ResumeParserError(f"AI OCR could not read {label}: {_friendly_openai_error(exc)}") from exc

    return clean_text(response.output_text)


def _ocr_image(image_bytes, mime_type, label="image"):
    if _selected_ai_provider() == "gemini":
        return _gemini_ocr_image(image_bytes, mime_type, label)
    return _openai_ocr_image(image_bytes, mime_type, label)


def _extract_text_from_pdf_with_openai_ocr(document):
    max_pages = _get_int_env("OPENAI_OCR_MAX_PAGES", 4, minimum=1, maximum=10)
    scale = _get_int_env("OPENAI_OCR_SCALE", 2, minimum=1, maximum=3)
    matrix = fitz.Matrix(scale, scale)
    page_texts = []

    page_count = min(len(document), max_pages)
    for page_index in range(page_count):
        page_number = page_index + 1
        page = document[page_index]
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        page_texts.append(_ocr_image(pixmap.tobytes("png"), "image/png", f"page {page_number}"))

    return clean_text("\n\n".join(page_texts))


def extract_text_from_pdf(file_path):
    try:
        global fitz
        import fitz
    except Exception as exc:
        raise ResumeParserError("PyMuPDF could not start on this machine. Close heavy apps or increase Windows paging file size, then try again.") from exc

    try:
        with fitz.open(file_path) as document:
            if document.is_encrypted:
                raise ResumeParserError("This PDF is password protected. Upload an unlocked resume.")
            text = "\n".join(page.get_text("text") for page in document)
            cleaned = clean_text(text)
            if len(cleaned) < 80:
                cleaned = _extract_text_from_pdf_with_openai_ocr(document)
    except ResumeParserError:
        raise
    except Exception as exc:
        raise ResumeParserError("The PDF could not be read. Please upload a valid, non-corrupted PDF.") from exc

    if len(cleaned) < 80:
        raise ResumeParserError("No readable resume text was found, even after AI OCR. Please upload a clearer resume scan.")
    return cleaned


def extract_text_from_docx(file_path):
    try:
        from docx import Document
    except Exception as exc:
        raise ResumeParserError("DOCX support is not installed. Run pip install -r requirements.txt, then try again.") from exc

    try:
        document = Document(file_path)
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        table_cells = [cell.text for table in document.tables for row in table.rows for cell in row.cells]
        text = "\n".join(paragraphs + table_cells)
    except Exception as exc:
        raise ResumeParserError("The DOCX file could not be read. Please upload a valid resume document.") from exc

    cleaned = clean_text(text)
    if len(cleaned) < 80:
        raise ResumeParserError("No readable resume text was found in this DOCX file.")
    return cleaned


def extract_text_from_txt(file_path):
    try:
        raw = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        raise ResumeParserError("The text file could not be read. Please upload a valid TXT resume.") from exc

    cleaned = clean_text(raw)
    if len(cleaned) < 80:
        raise ResumeParserError("No readable resume text was found in this TXT file.")
    return cleaned


def extract_text_from_image(file_path):
    mime_type = mimetypes.guess_type(file_path.name)[0] or "image/png"
    if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ResumeParserError("Unsupported image type. Upload JPG, PNG, or WEBP.")

    try:
        image_bytes = file_path.read_bytes()
    except Exception as exc:
        raise ResumeParserError("The image file could not be read. Please upload a valid resume image.") from exc

    cleaned = _ocr_image(image_bytes, mime_type, "resume image")
    if len(cleaned) < 80:
        raise ResumeParserError("No readable resume text was found in this image. Upload a clearer resume photo or scan.")
    return cleaned


def extract_text_from_resume(file_path):
    extension = file_path.suffix.lower()
    if extension == ".pdf":
        return extract_text_from_pdf(file_path)
    if extension == ".docx":
        return extract_text_from_docx(file_path)
    if extension == ".txt":
        return extract_text_from_txt(file_path)
    if extension in IMAGE_EXTENSIONS:
        return extract_text_from_image(file_path)
    raise ResumeParserError("Unsupported file type. Upload PDF, DOCX, TXT, JPG, PNG, or WEBP.")
