from __future__ import annotations

import io
import json
import os
from functools import lru_cache

from PIL import Image

from . import llm
from .metadata import analyze_metadata
from .models import AuthenticityResult, Evidence, MetadataResult

ITS_HIGH, ITS_LOW = 0.75, 0.40
WEIGHT_ITS = 0.85
WEIGHT_GEMINI = 0.15
ITS_MODEL_ID = "boluobobo/ItsNotAI-ai-detector-v2"


@lru_cache(maxsize=1)
def _load_itsnotai():
    import torch
    import torch.nn as nn
    from huggingface_hub import hf_hub_download
    from transformers import AutoImageProcessor, AutoModelForImageClassification

    model = AutoModelForImageClassification.from_pretrained(ITS_MODEL_ID)
    processor = AutoImageProcessor.from_pretrained(ITS_MODEL_ID)
    model.eval()

    meta_path = hf_hub_download(repo_id=ITS_MODEL_ID, filename="source_meta.json")
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    hidden_size = meta.get("hidden_size", model.config.hidden_size)

    binary_head_path = hf_hub_download(repo_id=ITS_MODEL_ID, filename="binary_head.pt")
    binary_head = nn.Sequential(nn.Dropout(0.1), nn.Linear(hidden_size, 2))
    binary_head.load_state_dict(torch.load(binary_head_path, map_location="cpu", weights_only=True))
    binary_head.eval()
    return model, processor, binary_head


def _itsnotai_probability(image_bytes: bytes) -> float | None:
    try:
        import torch

        model, processor, binary_head = _load_itsnotai()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        inputs = processor(img, return_tensors="pt")
        with torch.no_grad():
            if hasattr(model, "beit"):
                features = model.beit(**inputs).last_hidden_state[:, 0]
            elif hasattr(model, "vit"):
                features = model.vit(**inputs).last_hidden_state[:, 0]
            else:
                return None
            logits = binary_head(features)
            probs = torch.softmax(logits, dim=-1)[0]
            return float(probs[1].item())  # índice 1 = IA
    except Exception:
        return None


_VISUAL_PROMPT = (
    "Sos un perito forense de imágenes. Mirá esta imagen y decidí si parece generada o alterada con inteligencia "
    "artificial. Fijate en: piel o superficies demasiado lisas o cerosas, manos y dedos, dientes, orejas, texto o "
    "letreros deformados o ilegibles, objetos que se funden entre sí, fondos incoherentes, iluminación o sombras "
    "imposibles, simetría extraña, reflejos y detalles repetidos. Si no hay señales claras, respondé \"incierto\"; "
    "usá \"real\" solo si ves rasgos claros de una fotografía real (ruido de cámara, desenfoque natural, "
    "imperfecciones coherentes). No identifiques a ninguna persona.\n"
    'Respondé SOLO con JSON: {"opinion": "ia|real|incierto", "confianza": "alta|media|baja", '
    '"indicios": ["hasta 4 frases cortas en español sobre lo que viste"]}'
)


def gemini_visual(image_bytes: bytes) -> dict | None:
    if not llm.available():
        return None
    try:
        text, _ = llm.generate_parts([llm.image_part(image_bytes), {"text": _VISUAL_PROMPT}], json_mode=True, timeout=60)
        data = llm.parse_json(text)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    opinion = str(data.get("opinion", "")).lower().strip()
    if opinion not in ("ia", "real", "incierto"):
        return None
    conf = str(data.get("confianza", "")).lower().strip()
    clues = [str(c).strip() for c in data.get("indicios", []) if str(c).strip()][:4]
    return {"opinion": opinion, "confidence": conf if conf in ("alta", "media", "baja") else "baja", "clues": clues}


def _gemini_score(vis: dict | None) -> float | None:
    if vis is None:
        return None
    base = {"ia": 0.8, "incierto": 0.5, "real": 0.2}[vis["opinion"]]
    delta = {"alta": 0.1, "media": 0.0, "baja": -0.1}[vis["confidence"]]
    return max(0.05, min(0.95, base + delta))


def verdict(prob_its: float | None, meta: MetadataResult, vis: dict | None = None):
    if meta.c2pa_ai_declared:
        gens = f" ({', '.join(meta.c2pa_generators)})" if meta.c2pa_generators else ""
        return ("ia_declarada", "Generada con IA (lo declara la propia imagen)", "alta", f"La propia imagen lo declara en sus credenciales de contenido{gens}.", 1.0)

    if meta.ai_markers:
        extra = f" El detector ItsNotAI también la ve sospechosa ({prob_its:.0%})." if prob_its is not None and prob_its >= ITS_LOW else ""
        return ("ia_probable", "Probablemente generada con IA", "media", "Sus metadatos traen marcas típicas de un generador de imágenes." + extra, prob_its if prob_its is not None else 0.7)

    g_score = _gemini_score(vis)
    if prob_its is not None and g_score is not None:
        final = WEIGHT_ITS * prob_its + WEIGHT_GEMINI * g_score
    elif prob_its is not None:
        final = prob_its
    elif g_score is not None:
        final = g_score
    else:
        final = None

    if prob_its is not None and g_score is not None:
        if (prob_its >= 0.8 and g_score <= 0.2) or (prob_its <= 0.2 and g_score >= 0.8):
            return ("no_concluyente", "No se puede determinar (señales contradictorias)", "baja", f"ItsNotAI estima {prob_its:.0%} de IA, pero Gemini ve lo contrario (puntaje {g_score:.0%}). Ante esta contradicción, no se puede concluir.", final)

    if final is None:
        return ("no_evaluable", "No se pudo analizar", "baja", "Ni ItsNotAI ni Gemini pudieron ejecutarse y los metadatos no aportan pistas.", None)
    if final >= 0.85:
        return ("ia_probable", "Probablemente generada con IA", "alta", f"Señales convergentes: probabilidad estimada de IA del {final:.0%}.", final)
    if final >= 0.75:
        return ("ia_probable", "Probablemente generada con IA", "media", f"Probabilidad estimada de IA del {final:.0%}. Es un indicio fuerte, no una prueba.", final)
    if final >= 0.40:
        return ("no_concluyente", "No se puede determinar", "baja", f"Probabilidad estimada de IA del {final:.0%}: zona dudosa.", final)
    if meta.has_exif and meta.camera:
        return ("real_probable", "Probablemente una foto real", "media", f"Probabilidad estimada de IA baja ({final:.0%}) y metadatos de cámara ({meta.camera}).", final)
    return ("sin_evidencia", "No se detectaron señales de IA", "baja", f"Probabilidad estimada de IA baja ({final:.0%}) sin marcas de generador.", final)


def build_evidence(meta: MetadataResult, prob_its: float | None, its_status: str, vis: dict | None, vis_status: str) -> list[Evidence]:
    ev: list[Evidence] = []
    name = "Credenciales de contenido (C2PA)"
    if meta.c2pa_ai_declared:
        gens = f" ({', '.join(meta.c2pa_generators)})" if meta.c2pa_generators else ""
        ev.append(Evidence(name, "ia", f"Declaran que la imagen fue generada con IA{gens}."))
    elif meta.c2pa_present:
        ev.append(Evidence(name, "neutral", "Presentes, pero no declaran IA."))
    else:
        ev.append(Evidence(name, "neutral", "No se encontraron. Normal: se pierden al editar o recomprimir."))

    name = "Metadatos de cámara (EXIF)"
    if meta.has_exif and meta.camera:
        extra = (f", fecha {meta.taken_at}" if meta.taken_at else "") + (", con GPS" if meta.has_gps else "")
        ev.append(Evidence(name, "real", f"Cámara {meta.camera}{extra}. Coherente con foto real."))
    elif meta.has_exif:
        ev.append(Evidence(name, "neutral", "Hay EXIF, pero sin datos de cámara."))
    else:
        ev.append(Evidence(name, "neutral", "No tiene. Común en capturas y redes; no prueba nada."))

    name = "Marcas de generadores en metadatos"
    if meta.ai_markers:
        ev.append(Evidence(name, "ia", "; ".join(meta.ai_markers)))
    else:
        ev.append(Evidence(name, "neutral", "No se encontraron prompts ni nombres de generadores."))

    name = "Detector ItsNotAI v2"
    if prob_its is None:
        ev.append(Evidence(name, "na", f"No se pudo usar: {its_status or 'sin resultado'}."))
    elif prob_its >= ITS_HIGH:
        ev.append(Evidence(name, "ia", f"Estima {prob_its:.0%} de probabilidad de IA (alta confianza)."))
    elif prob_its >= ITS_LOW:
        ev.append(Evidence(name, "neutral", f"Estima {prob_its:.0%}: zona dudosa."))
    else:
        ev.append(Evidence(name, "neutral", f"Estima {prob_its:.0%}: no ve señales claras."))

    name = "Análisis visual con Gemini (apoyo)"
    if vis is None:
        ev.append(Evidence(name, "na", f"No se pudo usar: {vis_status or 'no disponible'}."))
    else:
        clues = " ".join(c if c.endswith(".") else c + "." for c in vis["clues"])
        if vis["opinion"] == "ia":
            ev.append(Evidence(name, "ia", f"Ve indicios de IA (confianza {vis['confidence']}). {clues}".strip()))
        elif vis["opinion"] == "real":
            ev.append(Evidence(name, "real", f"Ve rasgos de foto real (confianza {vis['confidence']}). {clues}".strip()))
        else:
            ev.append(Evidence(name, "neutral", f"No encuentra indicios claros. {clues}".strip()))
    return ev


def analyze_image(image_bytes: bytes, use_model: bool = True) -> AuthenticityResult:
    meta = analyze_metadata(image_bytes)
    notes: list[str] = []
    prob_its: float | None = None
    its_status = "desactivado en las opciones"
    vis = None
    vis_status = "desactivado en las opciones"

    if use_model:
        prob_its = _itsnotai_probability(image_bytes)
        its_status = "" if prob_its is not None else "no devolvió un resultado (modelo no descargado o error)"
        vis = gemini_visual(image_bytes)
        vis_status = "" if vis else ("Gemini no disponible" if not llm.available() else "Gemini no respondió")

    level, title, confidence, summary, final_prob = verdict(prob_its, meta, vis)

    if meta.c2pa_ai_declared and prob_its is not None and prob_its < ITS_LOW:
        notes.append(f"ItsNotAI estimó solo {prob_its:.0%}, pero C2PA declara IA. Lo declarado pesa más.")
    notes += [n for n in meta.notes if n.startswith("No se pudo leer")]
    notes.append("Los detectores fallan con imágenes comprimidas, recortadas o capturas; tomá el resultado como indicio.")
    
    evidence = build_evidence(meta, prob_its, its_status, vis, vis_status)
    return AuthenticityResult(final_prob, title, meta, "ItsNotAI v2", notes, level, confidence, summary, evidence)