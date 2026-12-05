from __future__ import annotations
import re
from . import llm

MAX_CLAIMS = 5
_ASSERTIVE = re.compile(
    r"\b(es|son|fue|fueron|era|hay|hubo|murió|murieron|anunció|anuncian|confirmó|confirman|"
    r"declaró|prohíbe|aprobó|aprobaron|descubrieron|causa|provoca|cura|ocurrió|"
    r"é|foi|foram|morreu|anunciou|confirmou|aprovou|causa|cura|is|was|were|confirmed|announced)\b", re.IGNORECASE)

def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?…])\s+|\n+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 15]

def heuristic_claims(text: str) -> list[str]:
    scored = []
    for s in split_sentences(text):
        score = 0
        score += 2 if re.search(r"\d", s) else 0
        score += 1 if re.search(r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}", s[1:]) else 0
        score += 1 if _ASSERTIVE.search(s) else 0
        score -= 2 if s.endswith("?") else 0
        if score >= 2:
            scored.append((score, s))
    scored.sort(key=lambda t: -t[0])
    return [s for _, s in scored[:MAX_CLAIMS]]

def extract_claims(text: str) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    if llm.available():
        prompt = (
            "Extraé de este texto hasta %d afirmaciones factuales que se puedan comprobar con fuentes "
            "(hechos, cifras, fechas, lugares, atribuciones). Ignorá opiniones y preguntas. "
            "Reescribí cada una como una oración autónoma, en el idioma del texto. "
            'Respondé SOLO con JSON: {"claims": ["...", "..."]}\n\nTEXTO:\n%s' % (MAX_CLAIMS, text[:4000])
        )
        try:
            data = llm.parse_json(llm.generate(prompt))
            claims = [c.strip() for c in data.get("claims", []) if isinstance(c, str) and c.strip()]
            if claims:
                return claims[:MAX_CLAIMS]
        except Exception:
            pass
    return heuristic_claims(text)
