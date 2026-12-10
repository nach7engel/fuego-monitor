#!/usr/bin/env python3
"""Diagnóstico de fuentes para AshWatch Fuego (solo lectura: no envía avisos).

1) Página ASHTAM de COCESNA (AISWEB): ¿trae los datos en el HTML o los pide
   aparte (JavaScript)? Si los pide aparte, muestra las direcciones candidatas.
2) Página del Advisory de FUEGO en el VAAC Washington: confirma que se lee
   y muestra el texto del advisory.

Todo sale en el registro de la ejecución (Actions > Diagnóstico fuentes Fuego).
"""
import re
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ASHTAM_URL = "https://apps.cocesna.org/AisWeb/pages/aisweb/ashtam.jsp"
ADVISORY_URL = "https://www.ospo.noaa.gov/products/atmosphere/vaac/volcanoes/FUEGO.html"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
           "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept-Language": "es-GT,es;q=0.9,en;q=0.8"}
# Textos que suelen delatar de dónde se cargan los datos
HINT = re.compile(r"""["']([^"'\s]*(?:\.json|\.do|\.action|\.jsp|/rest/|/api/|[Ss]ervlet|"""
                  r"""[Aa]shtam|ASHTAM|[Nn]otam|NOTAM)[^"'\s]*)["']""")
CALL = re.compile(r"(ajax\s*\(|fetch\s*\(|XMLHttpRequest|\$\.(?:get|post|getJSON)\s*\(|"
                  r"url\s*:|DataTable\s*\(|PrimeFaces|javax\.faces)", re.I)


def get(url):
    r = requests.get(url, headers=HEADERS, timeout=60)
    print(f"  HTTP {r.status_code} | {len(r.content)} bytes | {r.headers.get('content-type')}")
    return r


def show_calls(code, label, limit=40):
    lines = [l.strip() for l in code.splitlines() if CALL.search(l)]
    print(f"  {label}: {len(lines)} líneas con llamadas de datos")
    for l in lines[:limit]:
        print("    >", l[:220])
    hints = sorted(set(HINT.findall(code)))
    if hints:
        print(f"  {label}: direcciones candidatas")
        for h in hints[:60]:
            print("    *", h)


def cocesna():
    print("\n=== 1) COCESNA AISWEB - ASHTAM ===")
    print(" ", ASHTAM_URL)
    r = get(ASHTAM_URL)
    html = r.text
    soup = BeautifulSoup(html, "html.parser")
    print("  Cookies de sesión:", list(r.cookies.keys()) or "ninguna")
    for f in soup.find_all("form"):
        print(f"  FORM id={f.get('id')} method={f.get('method')} action={f.get('action')}")
    rows = soup.select("table tr")
    print(f"  Filas de tabla en el HTML: {len(rows)}")
    for tr in rows[:20]:
        cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        print("    |", " | ".join(cells)[:300])
    text = soup.get_text("\n", strip=True)
    print("  Veces que aparece FUEGO en el texto:", text.upper().count("FUEGO"))
    show_calls(html, "HTML")
    host = urlparse(ASHTAM_URL).netloc
    for i, s in enumerate(soup.find_all("script")):
        src = s.get("src")
        if not src:
            if CALL.search(s.get_text() or ""):
                print(f"\n  --- script en línea #{i} (primeros 3000 caracteres) ---")
                print(s.get_text()[:3000])
            continue
        js = urljoin(ASHTAM_URL, src)
        print("\n  JS:", js)
        if urlparse(js).netloc != host:
            print("    (de otro sitio: librería externa, se omite)")
            continue
        try:
            show_calls(get(js).text, "JS")
        except Exception as e:
            print("    ERROR ->", repr(e))
    print("\n  ----- HTML (primeros 8000 caracteres) -----")
    print(html[:8000])


def vaac():
    print("\n=== 2) VAAC WASHINGTON - FUEGO ===")
    print(" ", ADVISORY_URL)
    r = get(ADVISORY_URL)
    text = BeautifulSoup(r.text, "html.parser").get_text("\n", strip=True)
    keys = ("DTG:", "VOLCANO:", "PSN:", "AREA:", "SOURCE ELEV", "ADVISORY NR", "ERUPTION",
            "OBS VA", "EST VA", "FCST VA", "RMK", "NXT ADVISORY")
    for l in text.splitlines():
        if l.upper().startswith(keys) or "FVXX" in l:
            print("   ", l[:300])


if __name__ == "__main__":
    for step in (cocesna, vaac):
        try:
            step()
        except Exception as e:
            print("  ERROR ->", repr(e))
    print("\nDiagnóstico terminado.")
