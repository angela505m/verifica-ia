from __future__ import annotations
import io, re
from PIL import ExifTags, Image
from .models import MetadataResult

AI_PATTERN = re.compile(r"\b(stable diffusion|midjourney|dall[-·\s]?e|firefly|comfyui|automatic1111|novelai|gemini|sdxl|flux)\b", re.IGNORECASE)
PNG_AI_KEYS = ("parameters", "prompt", "workflow", "negative prompt")

def analyze_metadata(image_bytes: bytes) -> MetadataResult:
    res = MetadataResult()
    try:
        img = Image.open(io.BytesIO(image_bytes))
    except Exception as exc:
        res.notes.append(f"No se pudo leer la imagen para analizar metadatos ({exc}).")
        return res
    exif = img.getexif()
    if exif:
        res.has_exif = True
        tags = {ExifTags.TAGS.get(k, k): v for k, v in exif.items()}
        make, model = str(tags.get("Make", "")).strip(), str(tags.get("Model", "")).strip()
        res.camera = f"{make} {model}".strip()
        res.software = str(tags.get("Software", "")).strip()
        res.taken_at = str(tags.get("DateTime", "")).strip()
        res.has_gps = bool(exif.get_ifd(ExifTags.IFD.GPSInfo))
    for key, value in (img.info or {}).items():
        k = str(key).lower()
        if k in PNG_AI_KEYS:
            res.ai_markers.append(f"campo «{key}» presente (típico de generadores de imágenes)")
        if isinstance(value, bytes):
            value = value[:2000].decode("utf-8", "ignore")
        text = f"{k} {value}" if isinstance(value, str) else k
        found = AI_PATTERN.search(text[:4000])
        if found:
            res.ai_markers.append(f"mención de «{found.group(0).lower()}»")
    if res.software and AI_PATTERN.search(res.software):
        res.ai_markers.append(f"software declarado: {res.software}")
    lower = image_bytes.lower()
    if b"c2pa" in lower or b"jumb" in lower:
        res.c2pa_present = True
        if b"trainedalgorithmicmedia" in lower:
            res.c2pa_ai_declared = True
            for name, key in (("ChatGPT", b"chatgpt"), ("OpenAI", b"openai"), ("DALL-E", b"dall-e"), ("Adobe Firefly", b"firefly"), ("Gemini", b"gemini"), ("Microsoft", b"microsoft")):
                if key in lower:
                    res.c2pa_generators.append(name)
        res.notes.append("Las credenciales C2PA se detectan por su contenido, sin validar la firma.")
    res.ai_markers = list(dict.fromkeys(res.ai_markers))
    if not res.has_exif and not res.ai_markers:
        res.notes.append("La imagen no trae metadatos EXIF (común en capturas y redes sociales); no es concluyente.")
    return res
