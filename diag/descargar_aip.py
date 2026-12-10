#!/usr/bin/env python3
"""Descarga, sin modificar, las fuentes oficiales del eAIP Centroamérica (COCESNA)
que necesita AshWatch Fuego. Todo queda en la carpeta aip/ y GitHub lo entrega
como un ZIP en la página de la ejecución (sección Artifacts).

- Edición vigente: se toma de la página de historial del eAIP.
- AD 2 (HTML) de los aeropuertos candidatos: ARP, pistas, CTR/ATZ, radioayudas.
- MGGT: todas las cartas PDF de salidas, llegadas y aproximaciones (las páginas
  "B"/"ZOOM B" traen las tablas de codificación y las coordenadas de los waypoints).
- ENR 2.2 de Guatemala (CTR/ATZ) y las páginas ENR 3 (rutas) y ENR 4 (radioayudas
  y puntos significativos) enlazadas desde el índice ENR 0.6.
"""
import hashlib
import os
import re
import time
from pathlib import Path
from urllib.parse import quote, unquote, urljoin

import requests
from bs4 import BeautifulSoup

HISTORY = "https://www.cocesna.org/aipca/history.html"
FALLBACK = ("https://www.cocesna.org/aipca/AIP_2661/Eurocontrol/COCESNA/"
            "2026-11-26-NON AIRAC/html/index-es-ES.html")
AIRPORTS = ["MGGT", "MGSJ", "MGRT", "MGQZ", "MSLP"]
CHART_WORDS = ("DEP", "SID", "STAR", "ARR", "IAC", "ILS", "VOR")
OUT = Path("aip")
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
           "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept-Language": "es-GT,es;q=0.9,en;q=0.8"}
S = requests.Session()
S.headers.update(HEADERS)
LOG = []


def fix(url):
    """Codifica espacios y caracteres raros sin tocar lo ya codificado."""
    return quote(unquote(url), safe=":/?&=#%")


def get(url):
    r = S.get(fix(url), timeout=90)
    time.sleep(0.5)  # sin prisa: no cargar el servidor de COCESNA
    return r


def save(url, sub):
    name = unquote(url.rsplit("/", 1)[-1])
    path = OUT / sub / name
    try:
        r = get(url)
    except Exception as e:
        LOG.append(f"ERROR\t{sub}/{name}\t{e!r}\t{url}")
        print("  ERROR", name, repr(e))
        return None
    if r.status_code != 200:
        LOG.append(f"HTTP {r.status_code}\t{sub}/{name}\t-\t{url}")
        print(f"  HTTP {r.status_code}", name)
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    LOG.append(f"OK\t{sub}/{name}\t{len(r.content)} bytes sha256={hashlib.sha256(r.content).hexdigest()[:16]}\t{url}")
    print(f"  OK {sub}/{name} ({len(r.content)} bytes)")
    return r


def current_issue():
    try:
        html = get(HISTORY).text
        m = re.search(r"Currently Effective.*?href=\"([^\"]*index-es-ES\.html)\"", html, re.S | re.I)
        if not m:
            m = re.search(r"href=\"([^\"]*AIP_\d+/[^\"]*index-es-ES\.html)\"", html)
        if m:
            return urljoin(HISTORY, m.group(1))
    except Exception as e:
        print("Historial: ERROR ->", repr(e))
    return FALLBACK


def links(html, base, pred):
    out = []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        href = a["href"].split("#")[0]
        if href and pred(href):
            u = urljoin(base, href)
            if u not in out:
                out.append(u)
    return out


def main():
    OUT.mkdir(exist_ok=True)
    issue = os.getenv("AIP_INDEX") or current_issue()
    eaip = issue.replace("index-es-ES.html", "eAIP/")
    print("Edición del eAIP:", issue)
    (OUT / "EDICION.txt").write_text(f"{issue}\nDescargado: {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime())}\n")

    print("\n== AD 2 de aeropuertos ==")
    mggt = None
    for icao in AIRPORTS:
        r = save(eaip + f"ES-AD-2.{icao}-es-ES.html", "AD2")
        if icao == "MGGT" and r is not None:
            mggt = r

    print("\n== Cartas PDF de MGGT ==")
    if mggt is not None:
        base = fix(eaip + "ES-AD-2.MGGT-es-ES.html")
        pdfs = links(mggt.text, base, lambda h: h.lower().endswith(".pdf"))
        sel = [u for u in pdfs if any(w in unquote(u.rsplit("/", 1)[-1]).upper() for w in CHART_WORDS)]
        print(f"  {len(pdfs)} PDF enlazados, {len(sel)} de procedimientos")
        for u in sel:
            save(u, "MGGT_cartas")

    print("\n== ENR ==")
    save(eaip + "ES-MG-ENR-2.2-es-ES.html", "ENR")
    r = save(eaip + "ES-ENR-0.6-es-ES.html", "ENR")
    if r is not None:
        enr = links(r.text, fix(eaip + "ES-ENR-0.6-es-ES.html"),
                    lambda h: re.search(r"ENR-(3|4)\.\d", h) is not None and h.endswith(".html"))
        print(f"  {len(enr)} páginas ENR 3 / ENR 4 enlazadas")
        for u in enr:
            save(u, "ENR")

    (OUT / "LISTA.txt").write_text("\n".join(LOG) + "\n")
    ok = sum(1 for l in LOG if l.startswith("OK"))
    print(f"\nListo: {ok} archivos descargados, {len(LOG) - ok} con problema (ver aip/LISTA.txt).")


if __name__ == "__main__":
    main()
