"""Cliente mínimo de LLM (Gemini por REST)."""
from __future__ import annotations
import base64, io, json, os, re, time
import requests
from PIL import Image

BASE = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
LAST_ERROR = ""
RETRY_CODES = (429, 500, 502, 503, 504)
MAX_ALTERNATIVES = 2
_cache: dict = {}
_SKIP = ("preview", "exp", "image", "tts", "live", "audio", "embedding", "robotics", "computer", "vision", "learnlm", "gemma", "deep-research", "customtools", "transcribe", "omni", "lyria", "banana", "antigravity", "argon", "carbon", "hydrogen", "neon")
_ALLOWED = re.compile(r"^gemini-\d+\.\d+-flash(?:-lite)?$")

def available() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))

def _headers() -> dict:
    return {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}

def list_models(timeout: int = 20) -> list[dict]:
    r = requests.get(f"{BASE}/models", headers=_headers(), params={"pageSize": 200}, timeout=timeout)
    r.raise_for_status()
    return r.json().get("models", [])

def rank_models(models: list[dict]) -> list[str]:
    names = []
    for m in models:
        name = str(m.get("name", "")).removeprefix("models/")
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if not _ALLOWED.match(name):
            continue
        if any(s in name for s in _SKIP):
            continue
        names.append(name)
    def rank(n: str):
        return ([int(x) for x in re.findall(r"\d+", n)], "lite" not in n, n)
    return sorted(set(names), key=rank, reverse=True)

def pick_model(models: list[dict]) -> str | None:
    ranked = rank_models(models)
    return ranked[0] if ranked else None

def _ranked_cached() -> list[str]:
    if "ranked" not in _cache:
        try:
            _cache["ranked"] = rank_models(list_models())
        except Exception:
            _cache["ranked"] = []
    return _cache["ranked"]

def model() -> str:
    explicit = os.getenv("GEMINI_MODEL")
    if explicit:
        return explicit
    ranked = _ranked_cached()
    return ranked[0] if ranked else DEFAULT_MODEL

def _text_of(data: dict) -> str:
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts if isinstance(p, dict))

def _request(body: dict, timeout: int, retries: int) -> dict:
    global LAST_ERROR
    first = model()
    names = [first] + [m for m in _ranked_cached() if m != first][:MAX_ALTERNATIVES]
    last = "sin respuesta"
    for name in names:
        for attempt in range(retries + 1):
            try:
                resp = requests.post(f"{BASE}/models/{name}:generateContent", headers=_headers(), json=body, timeout=timeout)
            except Exception as exc:
                last = f"error de red con el modelo «{name}»: {type(exc).__name__}"
                if attempt < retries:
                    time.sleep(2 * (attempt + 1))
                    continue
                break
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    if not _text_of(data).strip():
                        raise ValueError("sin texto")
                except (KeyError, IndexError, ValueError, TypeError):
                    last = f"el modelo «{name}» respondió sin texto (posible bloqueo de seguridad)"
                    break
                LAST_ERROR = ""
                return data
            if resp.status_code == 400 and "thinkingConfig" in body.get("generationConfig", {}):
                body["generationConfig"].pop("thinkingConfig", None)
                continue
            last = f"Gemini respondió {resp.status_code} con el modelo «{name}»: {resp.text[:300]}"
            if resp.status_code in RETRY_CODES and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            break
    LAST_ERROR = last[:400]
    raise RuntimeError(last)

def generate(prompt: str, timeout: int = 60, retries: int = 2) -> str:
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "thinkingConfig": {"thinkingLevel": "LOW"}},
    }
    return _text_of(_request(body, timeout, retries))

def generate_parts(parts: list[dict], tools: list[dict] | None = None, json_mode: bool = False, timeout: int = 60, retries: int = 2) -> tuple[str, list[dict]]:
    body: dict = {"contents": [{"parts": parts}], "generationConfig": {}}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "LOW"}
    if tools:
        body["tools"] = tools
    data = _request(body, timeout, retries)
    chunks = data["candidates"][0].get("groundingMetadata", {}).get("groundingChunks", []) or []
    srcs = [{"title": c["web"].get("title", ""), "url": c["web"].get("uri", "")} for c in chunks if isinstance(c, dict) and c.get("web")]
    return _text_of(data), srcs

def image_part(image_bytes: bytes, max_side: int = 1600) -> dict:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}

def parse_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", text, flags=re.DOTALL)
        if m:
            return json.loads(m.group(1))
        raise
