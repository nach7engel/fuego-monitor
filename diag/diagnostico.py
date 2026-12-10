#!/usr/bin/env python3
"""Diagnóstico de fuentes para AshWatch Fuego - versión 2 (solo lectura: no envía avisos).

1) COCESNA AISWEB: muestra cómo ashtam.js arma la consulta y prueba las API
   api/ashtam/getall y api/parametro/getall (formato de los datos y si aparece FUEGO).
2) VAAC Washington - FUEGO: imprime el texto COMPLETO del advisory vigente.

Todo sale en el registro de la ejecución (Actions > Diagnóstico fuentes Fuego).
"""
import json
import re

import requests
from bs4 import BeautifulSoup

BASE = "https://apps.cocesna.org/AisWeb/"
PAGE = BASE + "pages/aisweb/ashtam.jsp"
JS = BASE + "js/ashtam.js"
APIS = [BASE + "api/parametro/getall", BASE + "api/ashtam/getall"]
ADVISORY_URL = "https://www.ospo.noaa.gov/products/atmosphere/vaac/volcanoes/FUEGO.html"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
           "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept-Language": "es-GT,es;q=0.9,en;q=0.8"}
KEYS = re.compile(r"apiBaseURL|apiURL|getall|getbycode|ashtamInterval|firurl|"
                  r"columns|\"data\"\s*:|data\s*:|dataSrc|type\s*:|method\s*:|headers", re.I)


def js_context(s):
    """Líneas de ashtam.js donde se arma la consulta (con 4 líneas de contexto)."""
    print("\n--- ashtam.js: cómo se arma la consulta ---")
    lines = requests.get(JS, headers={**HEADERS, "Referer": PAGE}, timeout=60).text.splitlines() \
        if s is None else s.get(JS, headers={"Referer": PAGE}, timeout=60).text.splitlines()
    shown, out = set(), 0
    for i, l in enumerate(lines):
        if KEYS.search(l) and "English.json" not in l:
            for j in range(max(0, i - 4), min(len(lines), i + 5)):
                if j not in shown:
                    shown.add(j)
                    print(f"{j + 1:5d}: {lines[j][:200]}")
                    out += 1
            print("      ...")
        if out > 450:
            print("      (corto aquí)")
            break


def show_json(data):
    if isinstance(data, dict):
        print("  Objeto con claves:", list(data.keys())[:30])
        for k in ("data", "aaData", "result", "items", "lista"):
            if isinstance(data.get(k), list):
                data = data[k]
                print(f"  -> uso la lista en '{k}'")
                break
    if isinstance(data, list):
        print(f"  Lista con {len(data)} registros")
        if data and isinstance(data[0], dict):
            print("  Campos del primer registro:", list(data[0].keys()))
        for i, r in enumerate(data[:3]):
            print(f"  Registro {i + 1}:", json.dumps(r, ensure_ascii=False)[:1500])
        fuego = [r for r in data if "FUEGO" in json.dumps(r, ensure_ascii=False).upper()]
        print(f"  Registros que mencionan FUEGO: {len(fuego)}")
        for r in fuego[:3]:
            print("  FUEGO:", json.dumps(r, ensure_ascii=False)[:3000])
    else:
        print("  Contenido:", json.dumps(data, ensure_ascii=False)[:3000])


def cocesna():
    print("\n=== 1) COCESNA AISWEB - API ===")
    s = requests.Session()
    s.headers.update(HEADERS)
    r = s.get(PAGE, timeout=60)
    print(f"  Página: HTTP {r.status_code} | cookies: {list(s.cookies.keys())}")
    try:
        js_context(s)
    except Exception as e:
        print("  ashtam.js ERROR ->", repr(e))
    for url in APIS:
        print("\n  API:", url)
        try:
            a = s.get(url, timeout=60, headers={"Referer": PAGE, "X-Requested-With": "XMLHttpRequest",
                                                 "Accept": "application/json, text/javascript, */*; q=0.01"})
            print(f"  HTTP {a.status_code} | {len(a.content)} bytes | {a.headers.get('content-type')}")
            try:
                show_json(a.json())
            except ValueError:
                print("  No es JSON. Primeros 2000 caracteres:")
                print(a.text[:2000])
        except Exception as e:
            print("  ERROR ->", repr(e))


def vaac():
    print("\n=== 2) VAAC WASHINGTON - FUEGO (texto completo) ===")
    r = requests.get(ADVISORY_URL, headers=HEADERS, timeout=60)
    print(f"  HTTP {r.status_code}")
    text = BeautifulSoup(r.text, "html.parser").get_text("\n", strip=True)
    print("  ¿La página trae el encabezado 'VA ADVISORY'?:", "VA ADVISORY" in text)
    m = re.search(r"(?:FVXX\S*[^\n]*\n)?(?:VA ADVISORY[^\n]*\n)?DTG:.*?NXT ADVISORY:[^\n]*", text, re.S)
    print(m.group(0) if m else "  No encontré el bloque DTG: ... NXT ADVISORY")


if __name__ == "__main__":
    for step in (cocesna, vaac):
        try:
            step()
        except Exception as e:
            print("  ERROR ->", repr(e))
    print("\nDiagnóstico terminado.")
