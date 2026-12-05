"""Orquesta los dos análisis independientes y arma el informe."""
from __future__ import annotations
import os
from . import authenticity, claims as claims_mod, context as context_mod, llm, ocr, sources, verification
from .models import LIMITATIONS, Report

def mode_notes(use_model: bool, llm_error: str | None = None) -> list[str]:
    notes = ["Detector de imágenes: activo." if use_model else "Detector de imágenes: desactivado (solo metadatos)."]
    err = llm.LAST_ERROR if llm_error is None else llm_error
    if not llm.available():
        notes.append("Modelo de lenguaje: no configurado; se usaron reglas simples y las fuentes se listan sin valorar.")
    elif err:
        notes.append("Modelo de lenguaje: no respondió en este análisis; se usaron reglas simples.")
    else:
        notes.append("Modelo de lenguaje: activo.")
    notes.append("Verificaciones publicadas por organizaciones de fact-checking: activas." if os.getenv("FACTCHECK_API_KEY") else "Verificaciones publicadas por organizaciones de fact-checking: no configuradas.")
    return notes

def run(image_bytes: bytes | None, text: str = "", use_model: bool = True, use_ocr: bool = True, use_context: bool = True) -> Report:
    text = (text or "").strip()
    auth = None
    extracted = ""
    if image_bytes:
        auth = authenticity.analyze_image(image_bytes, use_model=use_model)
        if use_ocr and not text:
            extracted = ocr.extract_text(image_bytes)
    source_text = text or extracted
    claim_list = claims_mod.extract_claims(source_text)
    results = [verification.verify_claim(c) for c in claim_list]
    llm_error = llm.LAST_ERROR
    llm_ok = llm.available() and not llm_error
    notes = mode_notes(use_model, llm_error)
    if extracted or (image_bytes and use_ocr and not text):
        notes.append(ocr.method_line(extracted))
    ctx = None
    if image_bytes and use_context:
        ctx = context_mod.check(image_bytes, source_text)
        notes.append(context_mod.method_summary())
    elif image_bytes:
        notes.append("Búsqueda de contexto: desactivada.")
    links = sources.reverse_search_links(source_text) if image_bytes else {}
    return Report(auth, extracted, results, links, notes, LIMITATIONS, llm_ok, ctx)
