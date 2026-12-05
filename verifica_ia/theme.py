from __future__ import annotations
from html import escape

FONTS = "https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap"

# Paleta: violeta profundo + coral. Estados: rojo coral (IA), verde (real), ámbar (dudoso), gris (sin dato), violeta (info)
TONES = {
    "ia": ("#E5484D", "#FDECEC"),
    "real": ("#128C6B", "#E4F6F0"),
    "warn": ("#C77700", "#FFF3DC"),
    "neutral": ("#5B5F7A", "#EEEFF6"),
    "info": ("#5B3FE0", "#EFEBFF"),
}

ICONS = {
    "upload": '<svg viewBox="0 0 48 48" width="44" height="44" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M14 33a9 9 0 0 1-1-17.9A12 12 0 0 1 36 17a8 8 0 0 1-1 16"/><path d="M24 40V23"/><path d="m18 28 6-6 6 6"/></svg>',
    "eye": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>',
    "doc": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    "check": '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-10"/></svg>',
}

CSS = f"""
@import url('{FONTS}');
:root {{
  color-scheme: light;
  --ink:#1B1740; --muted:#6A6C86; --line:#E6E3F5; --bg:#F7F5FF; --card:#FFFFFF;
  --brand:#5B3FE0; --brand-dark:#4429C2; --brand-soft:#EFEBFF; --accent:#FF6B57;
}}
html, body, .stApp, [class*="css"] {{ font-family:'Plus Jakarta Sans', system-ui, sans-serif !important; color:var(--ink); }}
.stApp {{ background: radial-gradient(1100px 420px at 50% -120px, #E9E2FF 0%, rgba(247,245,255,0) 70%), var(--bg); }}
header[data-testid="stHeader"] {{ background:transparent; }}
#MainMenu, footer {{ visibility:hidden; }}
.block-container {{ max-width: 860px !important; padding-top: 2.2rem !important; padding-bottom: 4rem !important; }}

/* ---------- Encabezado ---------- */
.vi-hero {{ text-align:center; margin: 0 0 1.6rem; }}
.vi-badge {{ display:inline-block; background:var(--brand-soft); color:var(--brand); font-weight:700; font-size:.78rem;
  letter-spacing:.06em; text-transform:uppercase; padding:.4rem .9rem; border-radius:999px; margin-bottom:1rem; }}
.vi-hero h1 {{ font-family:'Fraunces', Georgia, serif !important; font-weight:700; font-size:3.1rem; line-height:1.05;
  letter-spacing:-.02em; margin:0 0 .7rem; color:var(--ink); padding:0; }}
.vi-hero h1 em {{ font-style:normal; color:var(--brand); }}
.vi-hero p {{ color:var(--muted); font-size:1.08rem; max-width:620px; margin:0 auto; line-height:1.55; }}

/* ---------- Tarjeta de carga ---------- */
[data-testid="stFileUploader"] > section, [data-testid="stFileUploaderDropzone"] {{
  background:var(--card) !important; border:2px dashed #B9A9FF !important; border-radius:24px !important;
  padding: 2.6rem 1.5rem !important; min-height: 230px; display:flex; flex-direction:column; align-items:center;
  justify-content:center; text-align:center; transition: border-color .2s, box-shadow .2s, background .2s;
  box-shadow: 0 18px 40px -22px rgba(91,63,224,.35);
}}
[data-testid="stFileUploaderDropzone"]:hover {{ border-color:var(--brand) !important; background:#FCFBFF !important; }}
[data-testid="stFileUploaderDropzoneInstructions"] {{ flex-direction:column; align-items:center; margin:0 0 1rem; }}
[data-testid="stFileUploaderDropzoneInstructions"] svg {{ display:none; }}
[data-testid="stFileUploaderDropzoneInstructions"] span {{ font-size:0 !important; }}
[data-testid="stFileUploaderDropzoneInstructions"] > div > span:first-child::before {{
  content:"Arrastrá tu imagen hasta acá"; font-size:1.25rem; font-weight:700; color:var(--ink); display:block; }}
[data-testid="stFileUploaderDropzoneInstructions"] > div > span:last-child::before {{
  content:"PNG, JPG, JPEG o WEBP · hasta 200 MB"; font-size:.9rem; font-weight:500; color:var(--muted); display:block; margin-top:.3rem; }}
[data-testid="stFileUploaderDropzone"] button {{
  position:relative; background:var(--brand) !important; border:0 !important; border-radius:14px !important;
  padding:.85rem 2.2rem !important; min-width:190px; box-shadow:0 10px 22px -10px rgba(91,63,224,.8);
  transition: transform .15s, background .15s; }}
[data-testid="stFileUploaderDropzone"] button > * {{ display:none !important; }}
[data-testid="stFileUploaderDropzone"] button::after {{ content:"Subir imagen"; font-size:1rem; font-weight:700; color:#fff; white-space:nowrap; }}
[data-testid="stFileUploaderDropzone"] button:hover {{ background:var(--brand-dark) !important; transform: translateY(-1px); }}
/* la lista de archivos y su botón extra se ocultan: la vista previa ya muestra la imagen */
[data-testid="stFileUploader"] [data-testid*="File"]:not([data-testid*="Dropzone"]), [data-testid="stFileUploader"] [data-testid^="stFileChip"], [data-testid="stFileUploader"] [data-testid*="UploadedFile"], [data-testid="stFileUploader"] [data-testid*="Pagination"] {{ display:none !important; }}
[data-testid="stFileUploader"] section ~ *, [data-testid="stFileUploader"] > div:not(:has([data-testid="stFileUploaderDropzone"])):not([data-testid="stFileUploaderDropzone"]) {{ display:none !important; }}
[data-testid="stFileUploader"] label {{ display:none; }}
.vi-chips {{ display:flex; flex-wrap:wrap; gap:.55rem; justify-content:center; margin:1rem 0 1.4rem; }}
.vi-chip {{ display:inline-flex; align-items:center; gap:.4rem; background:var(--card); border:1px solid var(--line); color:var(--ink);
  border-radius:999px; padding:.42rem .95rem; font-size:.88rem; font-weight:600; }}
.vi-chip svg {{ color:var(--brand); }}
.vi-chips-title {{ text-align:center; color:var(--muted); font-size:.85rem; margin-top:1.2rem; }}

/* ---------- Campos ---------- */
.stTextArea label p {{ font-weight:700; color:var(--ink); font-size:.95rem; }}
.stTextArea [data-baseweb="textarea"], .stTextArea [data-baseweb="base-input"] {{ background:#fff !important; border:1.5px solid var(--line) !important;
  border-radius:16px !important; overflow:hidden; box-shadow:none !important; transition: border-color .2s, box-shadow .2s; }}
.stTextArea [data-baseweb="textarea"]:focus-within {{ border-color:var(--brand) !important; box-shadow:0 0 0 4px rgba(91,63,224,.12) !important; }}
.stTextArea textarea {{ background:transparent !important; border:0 !important; outline:0 !important; box-shadow:none !important;
  padding:1rem 1.1rem !important; font-size:.98rem; font-family:inherit; color:var(--ink) !important; }}
.stTextArea textarea::placeholder {{ color:#9A9BB3 !important; }}
div[data-testid="stExpander"] {{ background:transparent; border:0 !important; }}
div[data-testid="stExpander"] details {{ background:var(--card); border:1.5px solid var(--line) !important; border-radius:16px !important; box-shadow:none; }}
div[data-testid="stExpander"] summary {{ border-radius:16px; }}
div[data-testid="stExpander"] summary p {{ font-weight:600; }}
[data-testid="stImage"] img {{ border-radius:18px; box-shadow:0 14px 34px -18px rgba(27,23,64,.45); }}

/* ---------- Botones ---------- */
.stButton > button, .stDownloadButton > button {{ width:100%; }}
.st-key-quitar {{ display:flex; justify-content:center; margin:.6rem 0 .2rem; }}
.st-key-quitar button {{ width:auto !important; background:#fff !important; color:#E5484D !important; border:1.5px solid #F6C9CB !important;
  border-radius:999px !important; padding:.35rem 1.1rem !important; font-weight:700 !important; font-size:.9rem !important; box-shadow:none !important; }}
.st-key-quitar button:hover {{ background:#FDECEC !important; border-color:#E5484D !important; }}
.vi-preview {{ display:block; max-width:100%; max-height:380px; margin:1rem auto 0; border-radius:18px; box-shadow:0 14px 34px -18px rgba(27,23,64,.45); }}
.stButton > button[kind="primary"], .stDownloadButton > button {{
  background:linear-gradient(135deg, #6B4DF0, #4B2FD0) !important; color:#fff !important; border:0 !important;
  border-radius:16px !important; padding:.95rem 1.4rem !important; font-weight:700 !important; font-size:1.05rem !important;
  box-shadow:0 16px 28px -16px rgba(75,47,208,.9); transition: transform .15s, box-shadow .15s; }}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button:hover {{ transform:translateY(-1px); box-shadow:0 20px 30px -16px rgba(75,47,208,1); }}
.stButton > button[kind="primary"]:disabled {{ background:#CFC8EE !important; box-shadow:none; color:#fff !important; }}
.stDownloadButton > button {{ background:#fff !important; color:var(--brand) !important; border:1.5px solid #CFC5FF !important; box-shadow:none; }}

/* ---------- Resumen y resultados ---------- */
.vi-summary {{ display:grid; grid-template-columns:repeat(3,1fr); gap:.9rem; margin:1.2rem 0 2rem; }}
@media (max-width:700px) {{ .vi-summary {{ grid-template-columns:1fr; }} .vi-hero h1 {{ font-size:2.4rem; }} }}
.vi-mini {{ background:var(--card); border:1px solid var(--line); border-radius:20px; padding:1.1rem 1.2rem; }}
.vi-mini .ic {{ width:40px; height:40px; border-radius:12px; display:flex; align-items:center; justify-content:center; margin-bottom:.7rem; }}
.vi-mini .k {{ color:var(--muted); font-size:.78rem; font-weight:700; text-transform:uppercase; letter-spacing:.06em; }}
.vi-mini .v {{ font-weight:700; font-size:1.02rem; line-height:1.3; margin-top:.15rem; }}
.vi-sec {{ display:flex; align-items:center; gap:.8rem; margin:2.2rem 0 .3rem; }}
.vi-sec .n {{ width:34px; height:34px; border-radius:50%; background:var(--brand); color:#fff; font-weight:800; display:flex; align-items:center; justify-content:center; flex:none; }}
.vi-sec h2 {{ font-family:'Fraunces', Georgia, serif !important; font-size:1.6rem; margin:0; padding:0; font-weight:700; color:var(--ink); }}
.vi-sub {{ color:var(--muted); font-size:.95rem; margin:0 0 1rem 2.8rem; }}
.vi-result {{ background:var(--card); border:1px solid var(--line); border-radius:24px; padding:1.8rem; display:flex; gap:2rem; align-items:center;
  box-shadow:0 22px 44px -30px rgba(27,23,64,.45); }}
@media (max-width:700px) {{ .vi-result {{ flex-direction:column; text-align:center; }} }}
.vi-gauge {{ position:relative; width:170px; height:170px; flex:none; }}
.vi-gauge svg {{ transform:rotate(-90deg); }}
.vi-gauge .num {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; }}
.vi-gauge .num b {{ font-size:2.5rem; font-weight:800; line-height:1; }}
.vi-gauge .num span {{ font-size:.72rem; color:var(--muted); font-weight:600; margin-top:.25rem; text-transform:uppercase; letter-spacing:.05em; }}
.vi-pill {{ display:inline-block; border-radius:999px; padding:.35rem .9rem; font-weight:700; font-size:.82rem; }}
.vi-result h3 {{ font-size:1.45rem; margin:.6rem 0 .4rem; line-height:1.25; font-weight:800; color:var(--ink); padding:0; }}
.vi-result p {{ margin:0; color:var(--muted); line-height:1.55; }}
.vi-notice {{ border-radius:18px; padding:1.1rem 1.3rem; margin:.4rem 0; line-height:1.55; }}
.vi-notice b {{ display:block; font-size:1.05rem; margin-bottom:.25rem; }}
.vi-tips {{ margin:1rem 0 0; padding:0; list-style:none; }}
.vi-tips li {{ display:flex; gap:.55rem; align-items:flex-start; color:var(--ink); margin:.35rem 0; font-size:.95rem; }}
.vi-tips li svg {{ color:var(--brand); flex:none; margin-top:.2rem; }}
.vi-claim {{ background:var(--card); border:1px solid var(--line); border-radius:18px; padding:1rem 1.2rem; margin:.7rem 0; }}
.vi-claim .q {{ font-weight:600; margin:.5rem 0 .3rem; }}
.vi-claim p {{ color:var(--muted); margin:.2rem 0 .4rem; font-size:.95rem; line-height:1.5; }}
.vi-src {{ font-size:.9rem; margin:.25rem 0; }}
.vi-src a {{ color:var(--brand); font-weight:600; text-decoration:none; }}
.vi-src a:hover {{ text-decoration:underline; }}
.vi-tag {{ display:inline-block; border-radius:8px; padding:.1rem .5rem; font-size:.74rem; font-weight:700; margin-left:.3rem; }}
.vi-ev {{ display:flex; gap:.7rem; align-items:flex-start; padding:.6rem 0; border-bottom:1px solid var(--line); font-size:.94rem; line-height:1.5; }}
.vi-ev:last-child {{ border-bottom:0; }}
.vi-dot {{ width:10px; height:10px; border-radius:50%; margin-top:.5rem; flex:none; }}
.vi-foot {{ text-align:center; color:var(--muted); font-size:.82rem; margin-top:2.4rem; }}
"""


def tone_colors(tone: str) -> tuple[str, str]:
    return TONES.get(tone, TONES["neutral"])


def pill(text: str, tone: str) -> str:
    fg, bg = tone_colors(tone)
    return f'<span class="vi-pill" style="color:{fg};background:{bg}">{escape(text)}</span>'


def tag(text: str, tone: str) -> str:
    fg, bg = tone_colors(tone)
    return f'<span class="vi-tag" style="color:{fg};background:{bg}">{escape(text)}</span>'


def hero() -> str:
    return (
        '<div class="vi-hero"><span class="vi-badge">Verificador de imágenes e información</span>'
        '<h1>Verifica <em>IA</em></h1>'
        '<p>Subí una imagen o una captura y descubrí si fue creada con inteligencia artificial, '
        'si lo que dice tiene respaldo y si ya circulaba antes.</p></div>'
    )


def chips() -> str:
    items = [("eye", "Fotos y arte generado con IA"), ("doc", "Capturas de chats y noticias"), ("clock", "Imágenes reutilizadas")]
    body = "".join(f'<span class="vi-chip">{ICONS[i]}{escape(t)}</span>' for i, t in items)
    return f'<div class="vi-chips-title">Qué podés analizar</div><div class="vi-chips">{body}</div>'


def section(n: int, title: str, sub: str = "") -> str:
    s = f'<div class="vi-sec"><div class="n">{n}</div><h2>{escape(title)}</h2></div>'
    if sub:
        s += f'<div class="vi-sub">{escape(sub)}</div>'
    return s


def mini_card(icon: str, kicker: str, value: str, tone: str) -> str:
    fg, bg = tone_colors(tone)
    return (f'<div class="vi-mini"><div class="ic" style="color:{fg};background:{bg}">{ICONS[icon]}</div>'
            f'<div class="k">{escape(kicker)}</div><div class="v">{escape(value)}</div></div>')


def summary(cards: list[str]) -> str:
    return f'<div class="vi-summary">{"".join(cards)}</div>'


def gauge(prob: float | None, tone: str, size: int = 170) -> str:
    fg, _ = tone_colors(tone)
    r, c = 70, 2 * 3.14159265 * 70
    frac = 0 if prob is None else max(0.0, min(1.0, prob))
    text = "--" if prob is None else f"{prob:.0%}"
    return (
        f'<div class="vi-gauge" style="width:{size}px;height:{size}px"><svg width="{size}" height="{size}" viewBox="0 0 170 170">'
        f'<circle cx="85" cy="85" r="{r}" fill="none" stroke="#ECE9F8" stroke-width="14"/>'
        f'<circle cx="85" cy="85" r="{r}" fill="none" stroke="{fg}" stroke-width="14" stroke-linecap="round" '
        f'stroke-dasharray="{c * frac:.1f} {c:.1f}"/></svg>'
        f'<div class="num"><b style="color:{fg}">{text}</b><span>prob. de IA</span></div></div>'
    )


def result_card(prob: float | None, tone: str, pill_text: str, title: str, summary_text: str) -> str:
    return (
        f'<div class="vi-result">{gauge(prob, tone)}<div>{pill(pill_text, tone)}'
        f'<h3>{escape(title)}</h3><p>{escape(summary_text)}</p></div></div>'
    )


def notice(title: str, body: str, tone: str) -> str:
    fg, bg = tone_colors(tone)
    return f'<div class="vi-notice" style="background:{bg};color:{fg}"><b>{escape(title)}</b><span style="color:#2B2750">{escape(body)}</span></div>'


def tips(items: list[str]) -> str:
    return '<ul class="vi-tips">' + "".join(f"<li>{ICONS['check']}<span>{escape(t)}</span></li>" for t in items) + "</ul>"


def evidence_row(status: str, name: str, detail: str) -> str:
    tone = {"ia": "ia", "real": "real", "neutral": "neutral", "na": "warn"}.get(status, "neutral")
    fg, _ = tone_colors(tone)
    return f'<div class="vi-ev"><span class="vi-dot" style="background:{fg}"></span><div><b>{escape(name)}.</b> {escape(detail)}</div></div>'


def link(title: str, url: str) -> str:
    safe = url if url.startswith(("http://", "https://")) else "#"
    return f'<a href="{escape(safe, quote=True)}" target="_blank" rel="noopener noreferrer">{escape(title or url)}</a>'


def claim_card(status_text: str, tone: str, claim: str, explanation: str, source_lines: list[str]) -> str:
    srcs = "".join(f'<div class="vi-src">{s}</div>' for s in source_lines)
    return (f'<div class="vi-claim">{pill(status_text, tone)}<div class="q">«{escape(claim)}»</div>'
            f'<p>{escape(explanation)}</p>{srcs}</div>')


def footer() -> str:
    return '<div class="vi-foot">Verifica IA entrega indicios, no certezas. Contrastá siempre con fuentes confiables.</div>'