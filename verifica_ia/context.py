from __future__ import annotations
import ipaddress, itertools, os, re, socket, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urljoin, urlparse
import requests
from . import llm, sources
from .models import ContextResult, Match

MAX_PAGES = 10
STATUSES = ("reutilizada", "consistente", "sin_coincidencias", "no_concluyente")
TITLES = {
    "reutilizada": "Posible reutilización: la imagen ya circulaba antes o con otro contexto",
    "consistente": "Sin contradicciones con las apariciones encontradas",
    "sin_coincidencias": "No se encontraron apariciones previas de la imagen",
    "no_concluyente": "Resultado no concluyente sobre el contexto",
    "no_disponible": "No se pudo buscar el contexto automáticamente",
}
DATE_NOTE = "Las fechas se leen de las propias páginas y pueden ser inexactas: revisá los enlaces."

def method_summary() -> str:
    return "Búsqueda de contexto: búsqueda inversa de imágenes con respaldo en Gemini."

def _strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()

_META_KEYS = (r"(?:article:published_time|og:published_time|datepublished|date|pubdate|publishdate|publish-date|publish_date|dc\.date\.issued|dc\.date|parsely-pub-date|sailthru\.date)")
_META_PATTERNS = (
    re.compile(r'<meta[^>]+(?:property|name|itemprop)=["\']' + _META_KEYS + r'["\'][^>]*?content=["\']([^"\']+)["\']', re.I),
    re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*?(?:property|name|itemprop)=["\']' + _META_KEYS + r'["\']', re.I),
    re.compile(r'"datePublished"\s*:\s*"([^"]+)"', re.I),
)
_TIME_TAG = re.compile(r'<time[^>]+datetime=["\']([^"\']+)["\']', re.I)

def _iso(value: str) -> str:
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", value or "")
    if not m:
        return ""
    y, mo, d = (int(x) for x in m.groups())
    try:
        dt = date(y, mo, d)
    except ValueError:
        return ""
    if y < 1990 or dt > date.today():
        return ""
    return dt.isoformat()

def date_from_html(html: str) -> str:
    candidates = []
    for pat in _META_PATTERNS:
        for raw in pat.findall(html):
            iso = _iso(raw)
            if iso:
                candidates.append(iso)
    if candidates:
        return min(candidates)
    m = _TIME_TAG.search(html)
    return _iso(m.group(1)) if m else ""

def _public_url(url: str) -> bool:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return False
    return True

def fetch_date(url: str, timeout: int = 6) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; VerificaIA/1.0)"}
    try:
        for _ in range(4):
            if not _public_url(url):
                return ""
            r = requests.get(url, headers=headers, timeout=timeout, stream=True, allow_redirects=False)
            if r.status_code in (301, 302, 303, 307, 308):
                location = r.headers.get("location")
                r.close()
                if not location:
                    return ""
                url = urljoin(url, location)
                continue
            break
        else:
            return ""
        if "html" not in r.headers.get("content-type", "").lower():
            r.close()
            return ""
        raw = b"".join(itertools.islice(r.iter_content(65536), 16))
        r.close()
        return date_from_html(raw.decode(r.encoding or "utf-8", "ignore"))
    except Exception:
        return ""

_RECENT = re.compile(r"\b(hoy|ayer|anoche|esta (?:semana|mañana|noche|tarde)|hace (?:instantes|minutos|horas)|[uú]ltima hora|[uú]ltimas horas|reci[eé]n|ahora mismo|en este momento|hoje|ontem|agora|breaking)\b", re.I)
_YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")

def claimed_time(text: str, today: date) -> dict:
    years = [int(y) for y in _YEAR.findall(text or "") if int(y) <= today.year + 1]
    return {"recent": bool(_RECENT.search(text or "")), "year": max(years) if years else None}

def date_check(claim: dict, matches: list[Match], today: date) -> tuple[str, str] | None:
    dated = sorted(m.date for m in matches if m.date)
    if not dated:
        return None
    earliest = dated[0]
    days = (today - date.fromisoformat(earliest)).days
    if claim["recent"] and days > 90:
        return ("reutilizada", f"El texto presenta la imagen como reciente, pero hay una página con esta imagen fechada el {earliest} (hace {days} días).")
    if claim["year"] and int(earliest[:4]) < claim["year"]:
        return ("reutilizada", f"El texto sitúa el hecho en {claim['year']}, pero la imagen ya aparecía en una página fechada el {earliest}.")
    return None

def judge(text: str, matches: list[Match], entities: list[str]) -> tuple[str, str] | None:
    if not (llm.available() and text.strip() and matches):
        return None
    listing = "\n".join(f"[{i}] {m.title or m.url} | {m.date or 'sin fecha'} | {m.url}" for i, m in enumerate(matches))
    prompt = (
        "Sos un verificador de imágenes. El TEXTO acompaña una imagen. Abajo hay páginas web donde aparece la misma imagen. Evaluá si la imagen se usa con un contexto distinto.\n"
        "Reglas: usá SOLO esta información. 'reutilizada' únicamente si los títulos o fechas indican claramente otro hecho, lugar o fecha. 'consistente' si coinciden. En cualquier otro caso, 'no_concluyente'.\n"
        'Respondé SOLO con JSON: {"status": "reutilizada|consistente|no_concluyente", "explanation": "2 o 3 oraciones citando [n] de las páginas"}\n\n'
        f"TEXTO: {text[:1500]}\n\nASOCIADA CON: {', '.join(entities) or '(sin datos)'}\n\nPÁGINAS:\n{listing}"
    )
    try:
        data = llm.parse_json(llm.generate(prompt))
    except Exception:
        return None
    status = str(data.get("status", "")).lower().strip()
    if status not in ("reutilizada", "consistente", "no_concluyente"):
        return None
    return status, str(data.get("explanation", "")).strip() or "Sin explicación."

def _finish(matches: list[Match], entities: list[str], method: str, text: str, today: date) -> ContextResult:
    with ThreadPoolExecutor(max_workers=5) as pool:
        dates = list(pool.map(fetch_date, [m.url for m in matches]))
    for m, d in zip(matches, dates):
        m.date = d
    matches.sort(key=lambda m: (not m.date, m.date))
    dated = [m.date for m in matches if m.date]
    earliest = dated[0] if dated else ""
    claim = claimed_time(text, today)
    verdict = date_check(claim, matches, today) or judge(text, matches, entities)
    if verdict:
        status, expl = verdict
    elif not text.strip():
        status = "no_concluyente"
        expl = f"Se encontraron {len(matches)} páginas con esta imagen. Sin el texto que la acompaña, no se puede comparar el contexto."
    elif not earliest:
        status = "no_concluyente"
        expl = f"Se encontraron {len(matches)} páginas, pero ninguna tiene fecha legible."
    elif claim["recent"] or claim["year"]:
        status = "consistente"
        quando = "como reciente" if claim["recent"] else f"en {claim['year']}"
        expl = f"El texto presenta el hecho {quando} y la aparición más antigua es del {earliest}: no hay contradicción."
    else:
        status = "no_concluyente"
        expl = f"El texto no indica una fecha comparable. La aparición más antigua es del {earliest}."
    return ContextResult(status, TITLES[status], expl, matches, entities, method, earliest, [DATE_NOTE])

def google_lens_context(image_bytes: bytes, text: str, today: date | None = None) -> ContextResult:
    """Búsqueda inversa con Google Lens (paquete opcional, sin clave). Devuelve 'no_disponible' si no se puede usar."""
    today = today or date.today()
    try:
        from google_lens_scraper import GoogleLensScraper
    except ImportError:
        return ContextResult("no_disponible", TITLES["no_disponible"], "El motor de búsqueda inversa no está instalado.")
    method = "Google Lens (búsqueda inversa de imágenes)"
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as f:
        f.write(image_bytes)
        temp_path = f.name
    try:
        results = GoogleLensScraper().search(temp_path)
    except Exception:
        return ContextResult("no_disponible", TITLES["no_disponible"], "La búsqueda inversa no respondió.")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
    if not results:
        return ContextResult("sin_coincidencias", TITLES["sin_coincidencias"], "No se encontraron páginas con esta imagen.", [], [], method)
    matches: list[Match] = []
    seen: set[str] = set()
    for item in results:
        url = getattr(item, "url", "") or (item.get("url", "") if isinstance(item, dict) else "")
        title = getattr(item, "title", "") or (item.get("title", "") if isinstance(item, dict) else "")
        if url and url not in seen:
            seen.add(url)
            matches.append(Match(url=url, title=title or url, trusted=sources.is_trusted(url)))
        if len(matches) >= MAX_PAGES:
            break
    if not matches:
        return ContextResult("sin_coincidencias", TITLES["sin_coincidencias"], "No se encontraron páginas con esta imagen.", [], [], method)
    return _finish(matches, [], method, text, today)

def _trusted_title(title: str) -> bool:
    return "." in title and " " not in title and sources.is_trusted("https://" + title)

def gemini_context(image_bytes: bytes, text: str) -> ContextResult:
    prompt = (
        "Sos un verificador de imágenes. Usá la búsqueda web para averiguar si esta imagen ya circuló antes o con otro contexto.\n"
        f"TEXTO: <<<{(text or '(no hay texto)')[:1500]}>>>\n\n"
        "Respondé SOLO con este formato, una línea por campo:\n"
        "ESTADO: reutilizada | consistente | sin_coincidencias | no_concluyente\n"
        "PRIMERA_APARICION: fecha AAAA-MM-DD, o desconocida\n"
        "EXPLICACION: 2 o 3 oraciones basadas únicamente en lo que encontraste en la búsqueda\n"
        "Reglas: 'reutilizada' solo si encontraste páginas con otra fecha, lugar o hecho; 'sin_coincidencias' si no encontraste nada. No inventes fuentes."
    )
    out, srcs = llm.generate_parts([llm.image_part(image_bytes), {"text": prompt}], tools=[{"google_search": {}}], timeout=90)
    estado = re.search(r"ESTADO:\s*([a-z_]+)", out, re.I)
    status = estado.group(1).lower() if estado and estado.group(1).lower() in STATUSES else "no_concluyente"
    first = re.search(r"PRIMERA_APARICION:\s*([^\n]+)", out, re.I)
    earliest = _iso(first.group(1)) if first else ""
    expl = re.search(r"EXPLICACION:\s*(.+)", out, re.I | re.S)
    explanation = (expl.group(1).strip() if expl else out.strip())[:900] or "Sin explicación."
    matches = [Match(s["url"], s["title"], "", _trusted_title(s["title"])) for s in srcs[:MAX_PAGES] if s.get("url")]
    return ContextResult(status, TITLES[status], explanation, matches, [], "Gemini con Búsqueda de Google (método aproximado)", earliest, ["Método aproximado. " + DATE_NOTE])

def _add_dates(res: ContextResult, text: str, today: date) -> None:
    if not res.matches:
        return
    with ThreadPoolExecutor(max_workers=5) as pool:
        dates = list(pool.map(fetch_date, [m.url for m in res.matches]))
    for m, d in zip(res.matches, dates):
        m.date = d
    res.matches.sort(key=lambda m: (not m.date, m.date))
    dated = [m.date for m in res.matches if m.date]
    if dated and not res.earliest:
        res.earliest = dated[0]
    flagged = date_check(claimed_time(text, today), res.matches, today)
    if flagged and res.status != "reutilizada":
        res.notes.append("Ojo con las fechas: " + flagged[1])

def check(image_bytes: bytes, text: str = "", today: date | None = None) -> ContextResult:
    today = today or date.today()
    try:
        res = google_lens_context(image_bytes, text, today)
        if res.status != "no_disponible":
            return res
    except Exception:
        pass
    if llm.available():
        try:
            res = gemini_context(image_bytes, text or "")
            try:
                _add_dates(res, text or "", today)
            except Exception:
                pass
            return res
        except Exception:
            pass
    return ContextResult(
        "no_disponible", TITLES["no_disponible"],
        "Los servicios de búsqueda inversa no están disponibles en este momento. Probá de nuevo más tarde o usá los enlaces de comprobación manual.",
    )
