from __future__ import annotations
import os
from urllib.parse import quote_plus, urlparse
import requests
from .models import Source

TRUSTED_DOMAINS = (
    "reuters.com", "apnews.com", "afp.com", "bbc.com", "bbc.co.uk", "efe.com", "elpais.com", "nytimes.com", "theguardian.com", "dw.com", "france24.com",
    "maldita.es", "newtral.es", "chequeado.com", "colombiacheck.com", "aosfatos.org", "lupa.news", "boatos.org", "snopes.com", "politifact.com", "factcheck.org", "fullfact.org", "verificado.mx",
    "who.int", "un.org", "unesco.org", "nasa.gov", "paho.org"
)
OFFICIAL_LABELS = ("gov", "gob", "gub", "edu")

def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")

def is_trusted(url: str) -> bool:
    host = host_of(url)
    if not host:
        return False
    if any(host == d or host.endswith("." + d) for d in TRUSTED_DOMAINS):
        return True
    labels = host.split(".")
    return labels[-1] in ("gov", "edu") or (len(labels) >= 2 and labels[-2] in OFFICIAL_LABELS)

def fact_check_search(claim: str, lang: str = "es") -> list[Source]:
    key = os.getenv("FACTCHECK_API_KEY")
    if not key:
        return []
    try:
        r = requests.get("https://factchecktools.googleapis.com/v1alpha1/claims:search", params={"query": claim[:200], "languageCode": lang, "pageSize": 5, "key": key}, timeout=20)
        r.raise_for_status()
    except Exception:
        return []
    out: list[Source] = []
    for item in r.json().get("claims", []):
        for rev in item.get("claimReview", [])[:1]:
            out.append(Source(title=f"{rev.get('publisher', {}).get('name', 'Verificador')}: {rev.get('title') or item.get('text', '')[:80]}", url=rev.get("url", ""), snippet=item.get("text", ""), trusted=True, kind="factcheck", rating=rev.get("textualRating", "")))
    return out

def web_search(query: str, max_results: int = 6) -> list[Source]:
    try:
        from ddgs import DDGS
        rows = DDGS().text(query, max_results=max_results)
    except Exception:
        return []
    return [Source(r.get("title", ""), r.get("href", ""), r.get("body", ""), trusted=is_trusted(r.get("href", ""))) for r in rows if r.get("href")]

def gather(claim: str) -> list[Source]:
    sources = fact_check_search(claim) + web_search(claim)
    seen, unique = set(), []
    for s in sources:
        if s.url not in seen:
            seen.add(s.url)
            unique.append(s)
    unique.sort(key=lambda s: (s.kind != "factcheck", not s.trusted))
    return unique[:8]

def reverse_search_links(page_hint: str = "") -> dict[str, str]:
    return {
        "Google Lens (subí la imagen)": "https://lens.google.com/",
        "TinEye (subí la imagen)": "https://tineye.com/",
        "Bing Visual Search (subí la imagen)": "https://www.bing.com/visualsearch",
        **({"Buscar el texto en la web": f"https://duckduckgo.com/?q={quote_plus(page_hint[:150])}"} if page_hint else {})
    }
