from __future__ import annotations
import io
import os
import shutil
from PIL import Image
from . import llm

LAST_METHOD = ""
_WINDOWS_PATHS = (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe")
_PROMPT = (
    "Sos un sistema experto en OCR. Transcribí fielmente TODO el texto que aparece en esta imagen, "
    "manteniendo el orden de lectura. No resumas, no traduzcas, no agregues comentarios. "
    "Si realmente no hay NADA de texto, respondé exactamente: NINGUNO"
)

_reader = None

def _easyocr(image_bytes: bytes) -> str:
    global _reader
    try:
        import easyocr
        import numpy as np

        if _reader is None:
            _reader = easyocr.Reader(["es", "en", "pt"], gpu=False, verbose=False)
        img = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
        return " ".join(_reader.readtext(img, detail=0)).strip()
    except Exception:
        return ""

def _tesseract(image_bytes: bytes, lang: str) -> str:
    try:
        import pytesseract
    except ImportError:
        return ""
    if not shutil.which("tesseract"):
        for path in _WINDOWS_PATHS:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                break
    try:
        return pytesseract.image_to_string(Image.open(io.BytesIO(image_bytes)), lang=lang).strip()
    except Exception:
        return ""

def extract_text(image_bytes: bytes, lang: str = "spa+eng+por") -> str:
    global LAST_METHOD
    LAST_METHOD = ""
    
    # 1. Intentar con EasyOCR (El más robusto para capturas de chat)
    text = _easyocr(image_bytes)
    if len(text) >= 15:
        LAST_METHOD = "EasyOCR (local)"
        return text
        
    # 2. Intentar con Tesseract (Si EasyOCR falló)
    text = _tesseract(image_bytes, lang)
    if len(text) >= 15:
        LAST_METHOD = "Tesseract (local)"
        return text

    # 3. Intentar con Gemini (Último recurso)
    if llm.available():
        try:
            out, _ = llm.generate_parts([llm.image_part(image_bytes), {"text": _PROMPT}], timeout=60)
            out = out.strip()
            if out and not out.upper().startswith("NINGUNO"):
                LAST_METHOD = "Gemini (respaldo)"
                return out
        except Exception:
            pass
            
    if text:
        LAST_METHOD = "Tesseract (parcial)"
    return text

def method_line(extracted: str) -> str:
    if not extracted:
        return "Lectura de texto de la captura: no se pudo leer texto (la imagen no tiene texto o los motores fallaron)."
    return f"Lectura de texto de la captura: {LAST_METHOD}."