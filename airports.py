"""Aeropuertos cercanos al volcán (ARP del eAIP, AD 2.2) y cálculo de cercanía."""
import json
from math import radians, degrees, sin, cos, asin, sqrt, atan2
from pathlib import Path

try:
    AIRPORTS = json.loads((Path(__file__).parent / "data" / "airports.json").read_text())["airports"]
except Exception as e:  # un problema con este archivo nunca debe detener los avisos
    print("Aeropuertos: no pude cargar data/airports.json ->", repr(e))
    AIRPORTS = []

_P = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]


def _dist_brg(lat1, lon1, lat2, lon2):
    p1, p2 = radians(lat1), radians(lat2)
    dl = radians(lon2 - lon1)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    nm = 2 * 3440.065 * asin(sqrt(a))
    y = sin(dl) * cos(p2)
    x = cos(p1) * sin(p2) - sin(p1) * cos(p2) * cos(dl)
    return nm, (degrees(atan2(y, x)) + 360) % 360


def compass(brg):
    return _P[int((brg + 22.5) // 45) % 8]


def nearby(ref, max_nm=80, min_n=2, max_n=5):
    """Aeropuertos cerca de ref=(lat, lon): los que estén a <=max_nm; si hay
    menos de min_n, completa con los más cercanos."""
    if not ref:
        return []
    rows = []
    for a in AIRPORTS:
        nm, brg = _dist_brg(ref[0], ref[1], a["lat"], a["lon"])
        rows.append({"icao": a["icao"], "name": a["name"], "lat": a["lat"], "lon": a["lon"],
                     "nm": nm, "brg": brg})
    rows.sort(key=lambda r: r["nm"])
    sel = [r for r in rows if r["nm"] <= max_nm][:max_n]
    return sel if len(sel) >= min_n else rows[:min_n]
