from __future__ import annotations
from dataclasses import dataclass, field

ESTADOS = ("respaldada", "contradicha", "no verificable")

@dataclass
class Source:
    title: str
    url: str
    snippet: str = ""
    trusted: bool = False
    kind: str = "web"
    rating: str = ""

@dataclass
class MetadataResult:
    has_exif: bool = False
    camera: str = ""
    software: str = ""
    taken_at: str = ""
    has_gps: bool = False
    ai_markers: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    c2pa_present: bool = False
    c2pa_ai_declared: bool = False
    c2pa_generators: list[str] = field(default_factory=list)

@dataclass
class Evidence:
    name: str
    status: str
    detail: str

@dataclass
class AuthenticityResult:
    ai_probability: float | None
    label: str
    metadata: MetadataResult
    model_name: str = ""
    notes: list[str] = field(default_factory=list)
    level: str = "no_evaluable"
    confidence: str = ""
    summary: str = ""
    evidence: list[Evidence] = field(default_factory=list)

@dataclass
class ClaimResult:
    claim: str
    status: str
    explanation: str
    sources: list[Source] = field(default_factory=list)

@dataclass
class Match:
    url: str
    title: str = ""
    date: str = ""
    trusted: bool = False

@dataclass
class ContextResult:
    status: str
    title: str
    explanation: str
    matches: list[Match] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    method: str = ""
    earliest: str = ""
    notes: list[str] = field(default_factory=list)

@dataclass
class Report:
    authenticity: AuthenticityResult | None
    extracted_text: str
    claims: list[ClaimResult]
    reverse_search_links: dict[str, str]
    mode_notes: list[str]
    limitations: list[str]
    llm_active: bool = False
    context: ContextResult | None = None

    def claims_summary(self) -> str:
        if not self.claims:
            return "No se identificaron afirmaciones con datos concretos para verificar"
        counts = {e: sum(1 for c in self.claims if c.status == e) for e in ESTADOS}
        parts = [f"{n} {e}" for e, n in counts.items() if n]
        return f"{len(self.claims)} afirmaciones analizadas: " + ", ".join(parts)

    def to_markdown(self) -> str:
        icons = {"ia": "[IA]", "real": "[real]", "neutral": "[neutral]", "na": "[sin dato]"}
        out = ["# Informe Verifica IA", "", "## Resumen"]
        out.append(f"- Imagen: **{self.authenticity.label if self.authenticity else 'no se cargó imagen'}**")
        if self.context:
            out.append(f"- Contexto: **{self.context.title}**")
        out.append(f"- Información: {self.claims_summary()}")
        out += ["", "## 1. Autenticidad de la imagen"]
        a = self.authenticity
        if a is None:
            out.append("No se cargó ninguna imagen.")
        else:
            conf = f" (confianza {a.confidence})" if a.confidence else ""
            out.append(f"**{a.label}**{conf}")
            out.append("")
            out.append(a.summary)
            out += ["", "Qué encontró la aplicación:"]
            for e in a.evidence:
                out.append(f"- {icons.get(e.status, '[neutral]')} **{e.name}:** {e.detail}")
            if a.ai_probability is not None:
                out.append(f"- Probabilidad de IA estimada por el detector visual: {a.ai_probability:.0%}")
            for n in a.notes:
                out.append(f"- Nota: {n}")
        out += ["", "## 2. Verificación de la información (independiente de la sección 1)"]
        if not self.claims:
            out.append("No se identificaron afirmaciones verificables.")
        elif not self.llm_active:
            out.append("Aviso: sin modelo de lenguaje, la aplicación lista fuentes pero no valora si respaldan la afirmación.")
        for c in self.claims:
            out += ["", f"### «{c.claim}»", f"- Estado: **{c.status}**", f"- {c.explanation}"]
            for s in c.sources:
                tag = "fuente confiable" if s.trusted else "fuente no clasificada"
                if s.kind == "factcheck":
                    tag = f"verificación publicada ({s.rating})" if s.rating else "verificación publicada"
                out.append(f"  - [{s.title}]({s.url}) — {tag}")
        if self.context:
            c = self.context
            out += ["", "## 3. Contexto de la imagen: ¿ya circulaba antes?", f"**{c.title}**", "", c.explanation]
            if c.method:
                out.append(f"\nMétodo: {c.method}")
            if c.entities:
                out.append("\nAsociada en la web con: " + ", ".join(c.entities))
            for m in c.matches:
                tag = "fuente confiable" if m.trusted else "fuente no clasificada"
                out.append(f"- [{m.title or m.url}]({m.url}) — {m.date or 'sin fecha'} — {tag}")
            for n in c.notes:
                out.append(f"- Nota: {n}")
        if self.reverse_search_links:
            out += ["", "### Comprobación manual complementaria"]
            for name, url in self.reverse_search_links.items():
                out.append(f"- [{name}]({url})")
        if self.mode_notes:
            out += ["", "## Cómo se hizo este análisis"] + [f"- {n}" for n in self.mode_notes]
        out += ["", "## Limitaciones"] + [f"- {l}" for l in self.limitations]
        return "\n".join(out)

LIMITATIONS = [
    "Ninguna herramienta puede garantizar si un contenido es auténtico o falso; los resultados son indicios.",
    "Que una imagen sea generada por IA no significa que la información sea falsa, y que sea real no prueba que la noticia sea verdadera.",
    "La ausencia de metadatos es normal en capturas y redes sociales: no es evidencia de manipulación.",
    "Las fuentes se obtienen automáticamente y pueden estar incompletas o desactualizadas; revisá los enlaces.",
    "La búsqueda de contexto depende de lo que los buscadores hayan indexado y de las fechas que publican las páginas."
]
