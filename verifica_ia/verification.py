from __future__ import annotations
from . import llm, sources as src
from .models import ESTADOS, ClaimResult, Source

_FALSE = ("falso", "false", "engañ", "enganos", "incorrect", "fake", "mentira", "mentiroso", "pants", "fals", "montag")
_TRUE = ("verdadero", "true", "cierto", "correct", "verdade", "verídic")

def rating_to_status(rating: str) -> str | None:
    r = rating.lower()
    if any(w in r for w in _FALSE):
        return "contradicha"
    if any(w in r for w in _TRUE):
        return "respaldada"
    return None

def heuristic_verdict(claim: str, found: list[Source]) -> ClaimResult:
    for s in found:
        if s.kind == "factcheck":
            status = rating_to_status(s.rating)
            if status:
                return ClaimResult(claim, status, f"Un verificador ya evaluó una afirmación similar y la calificó como «{s.rating}». Confirmá que se trata del mismo hecho.", found)
    trusted = sum(1 for s in found if s.trusted)
    if found:
        msg = f"Se encontraron {len(found)} fuentes relacionadas ({trusted} confiables), pero sin un modelo de lenguaje no se puede determinar si respaldan o contradicen la afirmación. Revisalas manualmente."
    else:
        msg = "No se encontraron fuentes sobre esta afirmación."
    return ClaimResult(claim, "no verificable", msg, found)

def llm_verdict(claim: str, found: list[Source]) -> ClaimResult:
    listing = "\n".join(f"[{i}] {s.title} | {s.url} | {'CONFIABLE' if s.trusted else 'sin clasificar'}{' | calificación: ' + s.rating if s.rating else ''}\n    {s.snippet[:300]}" for i, s in enumerate(found))
    prompt = (
        "Sos un verificador de datos riguroso. Evaluá la AFIRMACIÓN usando SOLO las fuentes listadas.\n"
        "Reglas: 'respaldada' únicamente si fuentes confiables la confirman; 'contradicha' únicamente si fuentes confiables la desmienten; en cualquier otro caso (fuentes insuficientes, ambiguas, irrelevantes, o solo sin clasificar) usá 'no verificable'. No uses conocimiento propio.\n"
        'Respondé SOLO con JSON: {"status": "respaldada|contradicha|no verificable", "explanation": "2-3 oraciones en español citando [n] de las fuentes usadas"}\n\n'
        f"AFIRMACIÓN: {claim}\n\nFUENTES:\n{listing or '(ninguna)'}"
    )
    data = llm.parse_json(llm.generate(prompt))
    status = str(data.get("status", "")).lower().strip()
    if status not in ESTADOS:
        status = "no verificable"
    if not found:
        status = "no verificable"
    return ClaimResult(claim, status, str(data.get("explanation", "")).strip() or "Sin explicación.", found)

def verify_claim(claim: str) -> ClaimResult:
    found = src.gather(claim)
    if llm.available() and found:
        try:
            return llm_verdict(claim, found)
        except Exception:
            pass
    return heuristic_verdict(claim, found)
