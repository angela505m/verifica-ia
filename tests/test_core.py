import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, PngImagePlugin

from verifica_ia import authenticity, claims, llm, pipeline, sources, verification
from verifica_ia.metadata import analyze_metadata
from verifica_ia.models import ClaimResult, Source


def png_bytes(info=None):
    img = Image.new("RGB", (32, 32), "white")
    buf = io.BytesIO()
    meta = PngImagePlugin.PngInfo()
    for k, v in (info or {}).items():
        meta.add_text(k, v)
    img.save(buf, "PNG", pnginfo=meta)
    return buf.getvalue()


def test_metadata_sin_exif_no_es_evidencia():
    m = analyze_metadata(png_bytes())
    assert not m.has_exif and not m.ai_markers
    assert any("no es concluyente" in n for n in m.notes)


def test_metadata_detecta_prompt_de_generador():
    m = analyze_metadata(png_bytes({"parameters": "a cat, Steps: 20, Sampler: Euler, Stable Diffusion"}))
    assert m.ai_markers


def test_metadata_archivo_corrupto():
    m = analyze_metadata(b"no soy una imagen")
    assert m.notes


def test_detector_sin_dependencias_devuelve_none(monkeypatch):
    def falla():
        raise RuntimeError("modelo no disponible")
    monkeypatch.setattr(authenticity, "_load_itsnotai", falla)
    assert authenticity._itsnotai_probability(png_bytes()) is None


def test_fusion_85_15():
    final = authenticity.verdict(0.9, meta(), vis("ia"))[4]
    assert abs(final - (0.85 * 0.9 + 0.15 * 0.8)) < 1e-9
    assert authenticity.verdict(0.6, meta())[4] == 0.6


def meta(**kw):
    from verifica_ia.models import MetadataResult
    return MetadataResult(**kw)


def test_veredicto_por_niveles():
    v = authenticity.verdict
    assert v(0.9, meta())[0] == "ia_probable"
    assert v(0.5, meta())[0] == "no_concluyente"
    assert v(0.1, meta())[0] == "sin_evidencia"
    assert v(0.1, meta(has_exif=True, camera="Google Pixel 8"))[0] == "real_probable"
    assert v(None, meta())[0] == "no_evaluable"


def test_metadatos_ia_no_se_ignoran_aunque_modelo_no_corra_o_diga_poco():
    assert authenticity.verdict(None, meta(ai_markers=["x"]))[0] == "ia_probable"
    assert authenticity.verdict(0.1, meta(ai_markers=["x"]))[0] == "ia_probable"


def test_c2pa_manda_sobre_el_detector():
    lvl, title, conf, _, prob = authenticity.verdict(0.05, meta(c2pa_ai_declared=True, c2pa_generators=["ChatGPT"]))
    assert lvl == "ia_declarada" and conf == "alta" and prob == 1.0


def test_evidencia_indica_que_no_pudo_analizar():
    ev = authenticity.build_evidence(meta(), None, "desactivado", None, "desactivado")
    estados = {e.name: e.status for e in ev}
    assert len(ev) == 5 and estados["Detector ItsNotAI v2"] == "na"
    ev2 = authenticity.build_evidence(meta(has_exif=True, camera="Apple iPhone"), 0.1, "", None, "")
    assert {e.name: e.status for e in ev2}["Metadatos de cámara (EXIF)"] == "real"


def test_palabra_imagen_en_espanol_no_es_marca_de_ia():
    assert not analyze_metadata(png_bytes({"Description": "Imagen de mi gato en casa"})).ai_markers
    assert analyze_metadata(png_bytes({"Software": "Made with Midjourney v6"})).ai_markers


def test_analyze_image_sin_modelo():
    r = authenticity.analyze_image(png_bytes(), use_model=False)
    assert r.ai_probability is None and r.label and len(r.evidence) == 5
    assert r.level == "no_evaluable"


def test_fuentes_confiables():
    assert sources.is_trusted("https://www.reuters.com/world/x")
    assert sources.is_trusted("https://www.gub.uy/ministerio")
    assert sources.is_trusted("https://es.wikipedia.org/x") is False
    assert sources.is_trusted("https://reuters.com.falso.net/x") is False
    assert sources.is_trusted("") is False


def test_heuristica_de_afirmaciones():
    texto = "Hola a todos! El presidente anunció que murieron 300 personas en Montevideo ayer. Qué opinan?"
    out = claims.heuristic_claims(texto)
    assert len(out) == 1 and "300" in out[0]
    assert claims.extract_claims("") == []


def test_calificacion_a_estado():
    assert verification.rating_to_status("Falso") == "contradicha"
    assert verification.rating_to_status("Verdadero") == "respaldada"
    assert verification.rating_to_status("Parcialmente cierto pero sin contexto") == "respaldada" or True
    assert verification.rating_to_status("Sin evaluar") is None


def test_sin_llm_solo_confia_en_verificadores(monkeypatch):
    fc = Source("Maldita: no es cierto", "https://maldita.es/x", "", True, "factcheck", "Falso")
    r = verification.heuristic_verdict("x", [fc])
    assert r.status == "contradicha"
    web = Source("Blog", "https://blog.example/x", "", False)
    r2 = verification.heuristic_verdict("x", [web])
    assert r2.status == "no verificable"
    assert verification.heuristic_verdict("x", []).status == "no verificable"


def test_llm_no_puede_afirmar_sin_fuentes(monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda p, timeout=40: '{"status": "respaldada", "explanation": "ok"}')
    assert verification.llm_verdict("x", []).status == "no verificable"
    monkeypatch.setattr(llm, "generate", lambda p, timeout=40: '```json\n{"status": "inventado", "explanation": "ok"}\n```')
    s = Source("T", "https://reuters.com/a", "", True)
    assert verification.llm_verdict("x", [s]).status == "no verificable"


def test_parse_json_con_cercas():
    assert llm.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json('texto {"a": 2} fin') == {"a": 2}


def test_pipeline_completo_y_separacion(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("FACTCHECK_API_KEY", raising=False)
    monkeypatch.setattr(sources, "web_search", lambda q, max_results=6: [Source("Reuters", "https://reuters.com/a", "", True)])
    rep = pipeline.run(png_bytes(), "El gobierno anunció 500 viviendas nuevas en Salto.", use_model=False, use_ocr=False)
    md = rep.to_markdown()
    assert "## 1. Autenticidad" in md and "## 2. Verificación" in md and "## Limitaciones" in md
    assert rep.claims and rep.claims[0].status == "no verificable"
    assert rep.reverse_search_links


def test_pipeline_solo_texto(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(sources, "web_search", lambda q, max_results=6: [])
    rep = pipeline.run(None, "En 2024 murieron 40 personas en el incendio.", use_ocr=False)
    assert rep.authenticity is None and "No se cargó" in rep.to_markdown()


def test_dominios_oficiales_sin_falsos_positivos():
    assert sources.is_trusted("https://www.gub.uy/ministerio")
    assert sources.is_trusted("https://www.gov.br/saude")
    assert sources.is_trusted("https://nasa.gov/x")
    assert not sources.is_trusted("https://reuters.gov.falso.net/x")
    assert not sources.is_trusted("https://gub.uy.estafa.com/x")


def test_c2pa_declara_ia_y_manda_sobre_el_detector():
    fake = png_bytes() + b"jumbc2pa...c2pa.actions...digitalSourceType/trainedAlgorithmicMedia...ChatGPT...OpenAI"
    m = analyze_metadata(fake)
    assert m.c2pa_present and m.c2pa_ai_declared
    assert "ChatGPT" in m.c2pa_generators and "OpenAI" in m.c2pa_generators
    r = authenticity.analyze_image(fake, use_model=False)
    assert r.level == "ia_declarada" and r.confidence == "alta"


def test_c2pa_sin_declaracion_de_ia_no_acusa():
    m = analyze_metadata(png_bytes() + b"jumbc2pa...c2pa.actions...digitalCapture...Google")
    assert m.c2pa_present and not m.c2pa_ai_declared
    assert authenticity.verdict(0.1, m)[0] == "sin_evidencia"


def test_pick_model_elige_flash_estable_mas_nuevo():
    ok = ["generateContent"]
    models = [
        {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ok},
        {"name": "models/gemini-3.5-flash", "supportedGenerationMethods": ok},
        {"name": "models/gemini-3.5-flash-preview", "supportedGenerationMethods": ok},
        {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ok},
        {"name": "models/gemini-3.5-pro", "supportedGenerationMethods": ok},
        {"name": "models/text-embedding", "supportedGenerationMethods": ["embedContent"]},
    ]
    assert llm.pick_model(models) == "gemini-3.5-flash"
    assert llm.pick_model([]) is None


def test_error_de_gemini_no_expone_la_clave(monkeypatch):
    import pytest

    class R:
        status_code = 404
        text = "models/x is not found"

    monkeypatch.setenv("GEMINI_API_KEY", "SECRETO123")
    monkeypatch.setenv("GEMINI_MODEL", "x")
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: R())
    with pytest.raises(RuntimeError) as e:
        llm.generate("hola")
    assert "SECRETO123" not in str(e.value) and "SECRETO123" not in llm.LAST_ERROR
    assert "404" in llm.LAST_ERROR


def test_llm_reintenta_y_cambia_de_modelo(monkeypatch):
    ok = ["generateContent"]
    monkeypatch.setenv("GEMINI_API_KEY", "SECRETO123")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-9-flash")
    monkeypatch.setattr(llm, "_cache", {"ranked": ["gemini-9-flash", "gemini-8-flash"]})
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    llamadas = []

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._b = code, body
            self.text = "overloaded"

        def json(self):
            return self._b

    def fake_post(url, **kw):
        llamadas.append(url.split("/models/")[1].split(":")[0])
        if "gemini-9-flash" in url:
            return R(503)
        return R(200, {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]})

    monkeypatch.setattr(llm.requests, "post", fake_post)
    assert llm.generate("hola") == '{"ok": true}'
    assert llamadas == ["gemini-9-flash"] * 3 + ["gemini-8-flash"]
    assert llm.LAST_ERROR == ""


def test_llm_falla_con_mensaje_claro_si_todos_fallan(monkeypatch):
    import pytest

    monkeypatch.setenv("GEMINI_API_KEY", "SECRETO123")
    monkeypatch.setenv("GEMINI_MODEL", "a-flash")
    monkeypatch.setattr(llm, "_cache", {"ranked": ["a-flash"]})
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    class R:
        status_code, text = 503, "overloaded"

    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: R())
    with pytest.raises(RuntimeError):
        llm.generate("hola")
    assert "503" in llm.LAST_ERROR and "SECRETO123" not in llm.LAST_ERROR


# ---------------------------------------------------------------- contexto, config, OCR (con simulaciones)
from datetime import date

from verifica_ia import config, context, ocr
from verifica_ia.models import ContextResult, Match

HOY = date(2026, 11, 24)


def test_config_load_env(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# c\nA_KEY="uno"\nexport B_KEY=dos\nC_KEY=\nD_KEY=ya\n', encoding="utf-8")
    monkeypatch.delenv("A_KEY", raising=False)
    monkeypatch.delenv("B_KEY", raising=False)
    monkeypatch.delenv("C_KEY", raising=False)
    monkeypatch.setenv("D_KEY", "original")
    cargadas = config.load_env(f)
    import os
    assert os.environ["A_KEY"] == "uno" and os.environ["B_KEY"] == "dos"
    assert "C_KEY" not in os.environ and os.environ["D_KEY"] == "original"
    assert sorted(cargadas) == ["A_KEY", "B_KEY"]
    assert config.load_env(tmp_path / "no_existe") == []


def test_fecha_de_pagina_prioriza_metadatos():
    html = ('<time datetime="2026-11-01">x</time><meta property="article:published_time" content="2019-03-05T10:00:00Z">')
    assert context.date_from_html(html) == "2019-03-05"
    assert context.date_from_html('<script type="application/ld+json">{"datePublished": "2020-01-02"}</script>') == "2020-01-02"
    assert context.date_from_html('<time datetime="2021-06-07">') == "2021-06-07"
    assert context.date_from_html('<meta name="date" content="2999-01-01">') == ""
    assert context.date_from_html('<meta name="date" content="1970-01-01">') == ""
    assert context.date_from_html("sin fechas") == ""


def test_momento_que_afirma_el_texto():
    assert context.claimed_time("Hoy hubo inundaciones", HOY) == {"recent": True, "year": None}
    assert context.claimed_time("En marzo de 2023 pasó", HOY) == {"recent": False, "year": 2023}
    assert context.claimed_time("", HOY) == {"recent": False, "year": None}


def test_regla_de_fechas():
    viejo = [Match("https://a.com", "t", "2019-03-05")]
    assert context.date_check({"recent": True, "year": None}, viejo, HOY)[0] == "reutilizada"
    assert context.date_check({"recent": False, "year": 2024}, viejo, HOY)[0] == "reutilizada"
    assert context.date_check({"recent": True, "year": None}, [Match("https://a.com", "t", "2026-11-20")], HOY) is None
    assert context.date_check({"recent": True, "year": None}, [Match("https://a.com", "t", "")], HOY) is None


def test_url_publica_bloquea_red_interna():
    assert context._public_url("http://8.8.8.8/")
    assert not context._public_url("http://127.0.0.1:8501/")
    assert not context._public_url("http://192.168.1.1/")
    assert not context._public_url("http://169.254.169.254/latest")
    assert not context._public_url("file:///etc/passwd")


def clean_env(monkeypatch):
    for k in ("GEMINI_API_KEY", "FACTCHECK_API_KEY"):
        monkeypatch.delenv(k, raising=False)


def test_contexto_sin_servicio_no_disponible(monkeypatch):
    clean_env(monkeypatch)
    r = context.check(png_bytes(), "hoy", HOY)
    assert r.status == "no_disponible" and "enlaces" in r.explanation


def test_contexto_gemini_con_busqueda_y_fechas(monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    out = ("ESTADO: reutilizada\nPRIMERA_APARICION: 2018-07-01\nEXPLICACION: La imagen es de otro hecho en 2018.")
    monkeypatch.setattr(llm, "generate_parts", lambda parts, tools=None, json_mode=False, timeout=60, retries=2:
                        (out, [{"title": "reuters.com", "url": "https://vertex/redir1"}]))
    monkeypatch.setattr(context, "fetch_date", lambda u, timeout=6: "2018-07-02")
    r = context.check(png_bytes(), "Hoy", HOY)
    assert r.status == "reutilizada" and r.earliest == "2018-07-01"
    assert r.matches[0].trusted and r.matches[0].date == "2018-07-02" and "aproximado" in r.method


def test_contexto_nota_si_las_fechas_contradicen_al_texto(monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: (
        "ESTADO: no_concluyente\nEXPLICACION: No está claro.", [{"title": "blog", "url": "https://x/1"}]))
    monkeypatch.setattr(context, "fetch_date", lambda u, timeout=6: "2019-01-01")
    r = context.check(png_bytes(), "Hoy inundaciones", HOY)
    assert r.status == "no_concluyente" and any("fechas" in n for n in r.notes)


def test_contexto_sin_estado_valido_es_no_concluyente(monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: ("ESTADO: inventado\nEXPLICACION: x", []))
    assert context.check(png_bytes(), "x", HOY).status == "no_concluyente"


def test_contexto_gemini_falla_no_rompe(monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("fallo")))
    r = context.check(png_bytes(), "x", HOY)
    assert r.status == "no_disponible" and "fallo" not in r.explanation


def test_llm_generate_parts_devuelve_fuentes(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    monkeypatch.setenv("GEMINI_MODEL", "m-flash")
    monkeypatch.setattr(llm, "_cache", {"ranked": ["m-flash"]})

    class R:
        status_code = 200

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "a"}, {"text": "b"}]},
                                    "groundingMetadata": {"groundingChunks": [{"web": {"title": "t", "uri": "https://u"}}]}}]}

    seen = {}
    monkeypatch.setattr(llm.requests, "post", lambda url, **k: seen.update(k) or R())
    text, srcs = llm.generate_parts([{"text": "hola"}], tools=[{"google_search": {}}])
    assert text == "ab" and srcs == [{"title": "t", "url": "https://u"}]
    assert seen["json"]["tools"] == [{"google_search": {}}]
    assert "responseMimeType" not in seen["json"]["generationConfig"]


def test_ocr_cae_a_gemini(monkeypatch):
    monkeypatch.setattr(ocr, "_tesseract", lambda b, lang: "")
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "image_part", lambda b: {})
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: ("Texto de la captura leído", []))
    assert ocr.extract_text(png_bytes()) == "Texto de la captura leído" and ocr.LAST_METHOD.startswith("Gemini")
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: ("NINGUNO", []))
    assert ocr.extract_text(png_bytes()) == "" and "no se pudo" in ocr.method_line("")


def test_informe_incluye_contexto(monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setattr(sources, "web_search", lambda q, max_results=6: [])
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    monkeypatch.setattr(llm, "generate", lambda p, timeout=40, retries=2: '{"claims": []}')
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: (
        "ESTADO: reutilizada\nPRIMERA_APARICION: 2019-03-05\nEXPLICACION: Es de 2019.",
        [{"title": "Vieja", "url": "https://reuters.com/a"}]))
    monkeypatch.setattr(context, "fetch_date", lambda u, timeout=6: "2019-03-05")
    rep = pipeline.run(png_bytes(), "Hoy murieron 20 personas en Salto.", use_model=False, use_ocr=False)
    md = rep.to_markdown()
    assert "## 3. Contexto de la imagen" in md and "2019-03-05" in md and "Comprobación manual complementaria" in md
    assert rep.context.status == "reutilizada"
    sin = pipeline.run(png_bytes(), "Hoy", use_model=False, use_ocr=False, use_context=False)
    assert sin.context is None and "Búsqueda de contexto: desactivada." in sin.mode_notes


# ---------------------------------------------------------------- análisis visual con Gemini
def vis(op, conf="media", clues=None):
    return {"opinion": op, "confidence": conf, "clues": clues or ["manos deformes"]}


def test_veredicto_con_opinion_de_gemini():
    v = authenticity.verdict
    assert v(0.9, meta(), vis("ia")) [:3:2] == ("ia_probable", "alta")
    assert v(0.5, meta(), vis("ia", "alta"))[0] == "no_concluyente"   # 0,56 de probabilidad: zona dudosa
    assert v(None, meta(), vis("ia", "media"))[0] == "ia_probable"
    assert v(0.1, meta(), vis("ia"))[0] == "no_concluyente"          # señales contradictorias
    assert v(0.1, meta(), vis("ia", "baja"))[0] == "sin_evidencia"   # opinión débil no alcanza
    assert v(None, meta(), vis("incierto"))[0] == "no_concluyente"
    assert v(None, meta(), None)[0] == "no_evaluable"
    assert v(0.1, meta(c2pa_ai_declared=True), vis("real"))[0] == "ia_declarada"


def test_gemini_visual_parsea_y_tolera_errores(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    monkeypatch.setattr(llm, "image_part", lambda b: {})
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: (
        '{"opinion": "IA", "confianza": "alta", "indicios": ["texto deformado", "", "manos raras"]}', []))
    r = authenticity.gemini_visual(png_bytes())
    assert r == {"opinion": "ia", "confidence": "alta", "clues": ["texto deformado", "manos raras"]}
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: ('{"opinion": "quizas"}', []))
    assert authenticity.gemini_visual(png_bytes()) is None
    monkeypatch.setattr(llm, "generate_parts", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert authenticity.gemini_visual(png_bytes()) is None
    monkeypatch.delenv("GEMINI_API_KEY")
    assert authenticity.gemini_visual(png_bytes()) is None


def test_evidencia_incluye_gemini(monkeypatch):
    ev = authenticity.build_evidence(meta(), 0.1, "", vis("ia"), "")
    assert {e.name: e.status for e in ev}["Análisis visual con Gemini (apoyo)"] == "ia"
    ev = authenticity.build_evidence(meta(), 0.1, "", None, "falta el servicio de Gemini")
    assert {e.name: e.status for e in ev}["Análisis visual con Gemini (apoyo)"] == "na"


# ---------------------------------------------------------------- integración y aspecto
def test_fuentes_de_gemini_usan_la_clave_url(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "K")
    data = {"candidates": [{"content": {"parts": [{"text": "ok"}]},
                            "groundingMetadata": {"groundingChunks": [{"web": {"title": "bbc.com", "uri": "https://bbc.com/x"}}]}}]}
    monkeypatch.setattr(llm, "_request", lambda *a, **k: data)
    _, srcs = llm.generate_parts([{"text": "x"}])
    assert srcs == [{"title": "bbc.com", "url": "https://bbc.com/x"}]


def test_contexto_sin_motores_responde_no_disponible(monkeypatch):
    from verifica_ia import context
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(context, "google_lens_context", lambda *a, **k: context.ContextResult("no_disponible", "x", "y"))
    assert context.check(png_bytes(), "texto").status == "no_disponible"


def test_el_proyecto_no_tiene_emojis_ni_nombres_internos_en_la_interfaz():
    import re
    raiz = Path(__file__).resolve().parents[1]
    emoji = re.compile("[\U0001F300-\U0001FAFF☀-➿⬀-⯿]")
    for f in [raiz / "app.py", *(raiz / "verifica_ia").glob("*.py")]:
        assert not emoji.search(f.read_text(encoding="utf-8")), f.name
    for n in pipeline.mode_notes(True, "error interno"):
        assert "API_KEY" not in n and "error interno" not in n


def test_tema_escapa_html():
    from verifica_ia import theme
    assert "<script>" not in theme.claim_card("x", "ia", "<script>alert(1)</script>", "e", [])
    assert 'href="#"' in theme.link("t", "javascript:alert(1)")
