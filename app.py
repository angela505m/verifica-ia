import base64
from html import escape

import streamlit as st

from verifica_ia import config

config.load_env()

from verifica_ia import pipeline, theme  # noqa: E402

st.set_page_config(page_title="Verifica IA", page_icon=":material/verified_user:", layout="centered")
st.markdown(f"<style>{theme.CSS}</style>", unsafe_allow_html=True)

# nivel -> (tono, texto corto, qué hacer)
LEVELS = {
    "ia_declarada": ("ia", "Generada con IA", ["No la uses como prueba de que algo ocurrió.", "Si circula como real, avisá que fue creada con IA."]),
    "ia_probable": ("ia", "Probable IA", ["Buscá la fuente original antes de compartirla.", "Fijate en manos, dientes, textos y fondos."]),
    "no_concluyente": ("warn", "No concluyente", ["Probá con la imagen original, sin recortes ni compresión.", "Mirá la sección 3 para saber de dónde salió."]),
    "sin_evidencia": ("warn", "Sin señales de IA", ["La ausencia de señales no confirma que sea real.", "Buscá la fuente original."]),
    "real_probable": ("real", "Probable foto real", ["Que la foto sea real no prueba que la noticia sea cierta.", "Revisá la sección 3 para ver si fue reutilizada."]),
    "no_evaluable": ("neutral", "No evaluable", ["Probá con otro archivo (PNG o JPG)."]),
}
CONTEXT_TONES = {"reutilizada": "ia", "consistente": "real", "sin_coincidencias": "info", "no_concluyente": "warn", "no_disponible": "neutral"}
CONTEXT_SHORT = {"reutilizada": "Posible reutilización", "consistente": "Sin contradicciones", "sin_coincidencias": "Sin apariciones previas", "no_concluyente": "No concluyente", "no_disponible": "No disponible"}
CLAIM_TONES = {"respaldada": "real", "contradicha": "ia", "no verificable": "neutral"}


def html(block: str) -> None:
    st.markdown(block, unsafe_allow_html=True)


# ---------------------------------------------------------------- entrada
html(theme.hero())
st.session_state.setdefault("uploader_n", 0)


def quitar_imagen() -> None:
    st.session_state["uploader_n"] += 1  # un nuevo uploader vacío
    st.session_state.pop("last", None)


up = st.file_uploader("Imagen o captura de pantalla", type=["png", "jpg", "jpeg", "webp"], label_visibility="collapsed",
                      key=f"uploader_{st.session_state['uploader_n']}")
if up:
    b64 = base64.b64encode(up.getvalue()).decode()
    mime = "image/png" if up.name.lower().endswith(".png") else "image/webp" if up.name.lower().endswith(".webp") else "image/jpeg"
    html(f'<img class="vi-preview" alt="Imagen cargada" src="data:{mime};base64,{b64}">')
    with st.container(key="quitar"):
        st.button("×  Quitar imagen", on_click=quitar_imagen)
else:
    html(theme.chips())

text = st.text_area(
    "Texto que acompaña a la imagen (opcional)", height=120,
    placeholder="Pegá acá el mensaje o la noticia que viene con la imagen. Si subís una captura, la app intenta leer el texto sola.",
)
with st.expander("Opciones"):
    use_model = st.checkbox("Usar los detectores de IA", value=True)
    use_ocr = st.checkbox("Leer el texto de la captura automáticamente", value=True)
    use_context = st.checkbox("Buscar si la imagen ya circulaba antes", value=True)

if st.button("Analizar", type="primary", disabled=not (up or text.strip())):
    with st.spinner("Analizando, esto puede tardar unos segundos..."):
        st.session_state["last"] = {
            "report": pipeline.run(up.getvalue() if up else None, text, use_model=use_model, use_ocr=use_ocr, use_context=use_context),
            "has_image": bool(up), "text": text, "use_ocr": use_ocr,
        }

# ---------------------------------------------------------------- resultados
if "last" in st.session_state:
    last = st.session_state["last"]
    report, text, use_ocr, has_image = last["report"], last["text"], last["use_ocr"], last["has_image"]
    a, ctx = report.authenticity, report.context

    # Resumen de un vistazo
    cards = []
    if a is not None:
        tone, short, _ = LEVELS[a.level]
        cards.append(theme.mini_card("eye", "Imagen", short, tone))
    if report.claims:
        counts = {s: sum(1 for c in report.claims if c.status == s) for s in CLAIM_TONES}
        main = "contradicha" if counts["contradicha"] else "respaldada" if counts["respaldada"] else "no verificable"
        cards.append(theme.mini_card("doc", "Texto", report.claims_summary().split(":")[-1].strip().capitalize(), CLAIM_TONES[main]))
    else:
        cards.append(theme.mini_card("doc", "Texto", "Sin afirmaciones para verificar", "neutral"))
    if has_image:
        cards.append(theme.mini_card("clock", "Contexto", CONTEXT_SHORT[ctx.status] if ctx else "Desactivado", CONTEXT_TONES[ctx.status] if ctx else "neutral"))
    html(theme.summary(cards))

    # ---------- 1. Autenticidad ----------
    html(theme.section(1, "¿La imagen es de IA?", "Detector visual, metadatos y credenciales de origen."))
    if a is None:
        st.info("No se cargó ninguna imagen.")
    else:
        tone, short, todo = LEVELS[a.level]
        html(theme.result_card(a.ai_probability, tone, short, a.label, a.summary))
        conf = f"Seguridad del resultado: {a.confidence}." if a.confidence else ""
        if conf:
            st.caption(conf)
        html(theme.tips(todo))
        with st.expander("Ver cómo se llegó a este resultado"):
            html("".join(theme.evidence_row(e.status, e.name, e.detail) for e in a.evidence))
            for n in a.notes:
                st.caption(n)
            st.caption("No se detectan ediciones parciales, por ejemplo un objeto agregado con IA a una foto real.")

    # ---------- 2. Información ----------
    html(theme.section(2, "¿Es cierto lo que dice el texto?", "Se contrasta con verificaciones publicadas y fuentes de la web."))
    if report.extracted_text and not text.strip():
        with st.expander("Texto leído de la imagen"):
            st.text(report.extracted_text)
    if has_image and not text.strip() and use_ocr and not report.extracted_text:
        html(theme.notice("No se pudo leer texto de la imagen", "Pegá el texto de la noticia en el cuadro de arriba para verificarlo.", "warn"))
    elif not report.claims:
        msg = "No se encontraron afirmaciones con datos concretos para verificar." if (text.strip() or report.extracted_text) else "No hay texto para verificar. Escribí o pegá el texto que acompaña a la imagen."
        html(theme.notice("Nada para verificar", msg, "info"))
    elif not report.llm_active:
        html(theme.notice("Fuentes sin valorar", "En este momento no se pudo valorar si las fuentes confirman o desmienten cada afirmación. Se muestran las fuentes encontradas.", "warn"))
    for c in report.claims:
        lines = []
        for s in c.sources:
            if s.kind == "factcheck":
                t = theme.tag(f"verificación publicada ({s.rating})" if s.rating else "verificación publicada", "info")
            elif s.trusted:
                t = theme.tag("fuente confiable", "real")
            else:
                t = theme.tag("sin clasificar", "neutral")
            lines.append(theme.link(s.title, s.url) + t)
        if not c.sources:
            lines.append("No se encontraron fuentes sobre esta afirmación.")
        html(theme.claim_card(c.status.capitalize(), CLAIM_TONES.get(c.status, "neutral"), c.claim, c.explanation, lines))
    if report.claims:
        st.caption("«No verificable» significa que no hay fuentes confiables suficientes para confirmarlo o desmentirlo, no que sea falso.")

    # ---------- 3. Contexto ----------
    if has_image:
        html(theme.section(3, "¿La imagen ya circulaba antes?", "Sirve para detectar fotos reales reutilizadas con otra fecha, lugar o hecho."))
        if ctx is None:
            html(theme.notice("Búsqueda desactivada", "Activá la búsqueda de contexto en las opciones.", "info"))
        else:
            html(theme.notice(ctx.title, ctx.explanation, CONTEXT_TONES[ctx.status]))
            if ctx.matches:
                st.markdown("**Páginas donde aparece** (las más antiguas primero)")
                rows = []
                for m in ctx.matches:
                    t = theme.tag("fuente confiable", "real") if m.trusted else theme.tag("sin clasificar", "neutral")
                    rows.append(theme.link(m.title or m.url, m.url) + f' <span style="color:#6A6C86">· {escape(m.date or "sin fecha")}</span>' + t)
                html("".join(f'<div class="vi-src">{r}</div>' for r in rows))
            for n in ctx.notes:
                st.caption(n)
        if report.reverse_search_links:
            with st.expander("Comprobarlo a mano (Google Lens, TinEye, Bing)"):
                for name, url in report.reverse_search_links.items():
                    st.markdown(f"- [{name}]({url})")

    with st.expander("Cómo se hizo este análisis y límites"):
        for n in report.mode_notes + report.limitations:
            st.write("- " + n)

    st.download_button("Descargar informe completo (.md)", data=report.to_markdown(), file_name="informe_verifica_ia.md", mime="text/markdown")
    html(theme.footer())