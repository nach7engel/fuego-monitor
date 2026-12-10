"""Procedimientos RNAV/RNP de la aerolínea (APP, SID, STAR) y su afectación por la ceniza.

Datos: data/procedures.json (eAIP Centroamérica, AD 2 MGGT: tablas de codificación y listas de
waypoints). Un problema con este archivo nunca debe detener los avisos: si falta o está
dañado, el módulo queda vacío.

Mapa (reglas acordadas):
- Libres: gris delgado, sin placa, sin flechas ni fijos (de fondo).
- Afectados por la pluma actual (magenta) o solo por un pronóstico (ámbar): trazo de color,
  flecha de sentido, fijos con su rol y placa "APP/SID/STAR + nombre + estado".
- APP línea simple, SID línea doble, STAR raya larga. Frustrada: se evalúa siempre y se
  dibuja solo si está afectada (raya corta).
"""
import json, math
from pathlib import Path

from navroutes import clip, _nm
import ctr as ctr_mod

try:
    DATA = json.loads((Path(__file__).parent / "data" / "procedures.json").read_text())
except Exception as e:
    print("Procedimientos: no pude cargar data/procedures.json ->", repr(e))
    DATA = {"airports": []}

MAG, AMB, GRY = "#B0127A", "#E08A00", "#8A96A3"   # afectado / solo pronóstico / libre
RWY_COL = "#2B2B2B"
TAG = {"now": "AFECTADO", "fc": "PRONÓSTICO", "ok": "LIBRE"}
COL = {"now": MAG, "fc": AMB, "ok": GRY}
VT = {"solapa": "vertical conflict: YES", "sin solape": "vertical conflict: NO",
      "n/d": "vertical conflict: N/A"}
STAR_LS = (0, (8, 3))      # STAR: raya larga
MISSED_LS = (0, (3, 2))    # frustrada: raya corta
ORDER = ["ASHTAM", "OBS", "EST", "+6", "+12", "+18"]


def dms(s):
    """'143413.4296N 0903153.8064W' -> (lat, lon) en grados decimales."""
    a, o = s.split()
    lat = int(a[0:2]) + int(a[2:4]) / 60 + float(a[4:-1]) / 3600
    lon = int(o[0:3]) + int(o[3:5]) / 60 + float(o[5:-1]) / 3600
    return (-lat if a[-1] == "S" else lat, -lon if o[-1] == "W" else lon)


def _rf(a, b, c, turn, n=24):
    """Arco RF de a a b con centro c. L = antihorario, R = horario."""
    k = math.cos(math.radians(c[0]))
    ang = lambda p: math.atan2(p[0] - c[0], (p[1] - c[1]) * k)
    r = (math.hypot(a[0] - c[0], (a[1] - c[1]) * k) + math.hypot(b[0] - c[0], (b[1] - c[1]) * k)) / 2
    t0, t1 = ang(a), ang(b)
    if turn == "L":
        while t1 <= t0:
            t1 += 2 * math.pi
    else:
        while t1 >= t0:
            t1 -= 2 * math.pi
    return [(c[0] + r * math.sin(t0 + (t1 - t0) * i / n),
             c[1] + r * math.cos(t0 + (t1 - t0) * i / n) / k) for i in range(n + 1)]


def _prepare(apt):
    if "_w" in apt:
        return apt
    apt["_w"] = {k: dms(v) for k, v in apt["wpt"].items()}
    apt["_arp"] = dms(apt["arp"])
    for P in apt["procedures"]:
        for L in P.get("legs", []) + P.get("missed", []):
            a, b = apt["_w"][L["from"]], apt["_w"][L["to"]]
            L["_path"] = (_rf(a, b, apt["_w"][L["center"]], L["turn"])
                          if L.get("type") == "RF" else [a, b])
    return apt


def airports_near(ref, max_nm=40):
    """Aeropuertos con procedimientos cargados a max_nm o menos del punto de referencia."""
    if not ref:
        return []
    out = []
    for apt in DATA.get("airports", []):
        try:
            apt = _prepare(apt)
        except Exception as e:  # dato mal escrito: se avisa y se omite ese aeropuerto
            print(f"Procedimientos {apt.get('icao', '?')}: dato inválido ->", repr(e))
            continue
        if _nm(ref, apt["_arp"]) <= max_nm:
            out.append(apt)
    return out


def _limits(L):
    lo, hi = L["alt"]
    return {"lower": f"{lo} FT", "upper": f"{hi} FT" if hi is not None else "UNL"}


def evaluate(apts, sources):
    """sources: [{'src','key','poly','levels','current'}] (ASHTAM y capas del Advisory).
    -> lista de resultados por procedimiento, con los tramos afectados y su estado."""
    res = []
    for apt in apts:
        for P in apt["procedures"]:
            r = {"apt": apt, "P": P, "legs": [], "state": "ok"}
            for part in ("legs", "missed"):
                for L in P.get(part, []):
                    hits = []
                    for s in sources:
                        if len(s["poly"]) < 3:
                            continue
                        segs = [q for x, y in zip(L["_path"], L["_path"][1:]) for q in clip(x, y, s["poly"])]
                        if not segs:
                            continue
                        v = ctr_mod.vertical(s["levels"], _limits(L))
                        hits.append({"src": s, "segs": segs, "v": v,
                                     "nm": sum(_nm(q[0], q[1]) for q in segs)})
                    r["legs"].append({"L": L, "part": part, "hits": hits})
                    if hits:
                        if any(h["src"]["current"] for h in hits):
                            r["state"] = "now"
                        elif r["state"] == "ok":
                            r["state"] = "fc"
            res.append(r)
    return res


def label(P):
    """'RNP W RWY 02' (APP, ya trae la pista) o 'IMASO 2D RWY 20' (SID/STAR)."""
    return P["name"] if P["kind"] == "APP" else f"{P['name']} RWY {P['rwy']}"


def _vt_rank(v):
    return {"solapa": 2, "n/d": 1, "sin solape": 0}[v]


def lines(res, short, detail=False):
    """Texto del aviso. Por fuente: NM dentro de la pluma y el conflicto vertical más desfavorable.
    detail=False (ntfy, límite ~4 KB): agrupa los procedimientos con el mismo efecto en una línea.
    detail=True (correo): una línea por procedimiento con sus tramos afectados.
    Los libres van al final, una línea por tipo."""
    out, free, groups = [], {"APP": [], "SID": [], "STAR": []}, {}
    for r in res:
        P = r["P"]
        hit = [lg for lg in r["legs"] if lg["hits"]]
        if not hit:
            free[P["kind"]].append(P)
            continue
        by = {}
        for lg in hit:
            for h in lg["hits"]:
                k = h["src"]["key"]
                e = by.setdefault(k, {"nm": 0.0, "v": "sin solape"})
                e["nm"] += h["nm"]
                if _vt_rank(h["v"]) > _vt_rank(e["v"]):
                    e["v"] = h["v"]
        parts = []
        for k in sorted(by, key=lambda k: ORDER.index(k) if k in ORDER else 99):
            nm = f"{by[k]['nm']:.0f}" if by[k]["nm"] >= 1 else "<1"
            parts.append(f"{short.get(k, k)} {nm} NM ({VT[by[k]['v']]})")
        effect = "; ".join(parts)
        if detail:
            tramos = [f"{lg['L']['from']}-{lg['L']['to']}" + (" (frustrada)" if lg["part"] == "missed" else "")
                      for lg in hit]
            out.append(f"{P['kind']} {label(P)} [{TAG[r['state']]}]: {effect} | tramos: {', '.join(tramos)}")
        else:
            groups.setdefault((P["kind"], r["state"], effect), []).append(label(P))
    for (kind, state, effect), names in groups.items():
        out.append(f"{kind} {', '.join(names)} [{TAG[state]}]: {effect}")
    for k in ("APP", "SID", "STAR"):
        if k == "APP" and free[k]:
            out.append(f"APP libres ({len(free[k])}): " + ", ".join(P["name"] for P in free[k]))
        elif free[k]:  # SID/STAR: una línea por pista, sin repetir "RWY"
            by_rwy = {}
            for P in free[k]:
                by_rwy.setdefault(P["rwy"], []).append(P["name"])
            out.append(f"{k} libres ({len(free[k])}): " + " | ".join(
                f"RWY {rw}: {', '.join(n)}" for rw, n in by_rwy.items()))
    return out


def flags(res):
    """('now' si algún procedimiento lo toca la ceniza actual, 'fc' si solo un pronóstico, '' si ninguno)."""
    st = {r["state"] for r in res}
    return "now" if "now" in st else ("fc" if "fc" in st else "")


def points(apts):
    """Puntos que el mapa debe incluir: pista y fijos a 15 NM o menos del aeropuerto."""
    pts = []
    for apt in apts:
        for f, p in apt["_w"].items():
            if _nm(apt["_arp"], p) <= 15 and not f.startswith("GTC"):
                pts.append(p)
    return pts


def draw(ax, res, kw, xc, stroke):
    """Dibuja pista y procedimientos (libres de fondo; afectados encima, con flechas y fijos).
    Devuelve los elementos de leyenda que corresponden."""
    import matplotlib.patheffects as pe
    from matplotlib.lines import Line2D
    from matplotlib.patches import FancyArrowPatch
    tr = ax.transData if xc == "data" else xc
    WS = [stroke]
    fixes, drew_missed, drew = {}, False, set()
    for r in sorted(res, key=lambda r: r["state"] != "ok"):  # libres primero (debajo)
        col = COL[r["state"]]
        kind = r["P"]["kind"]
        free = r["state"] == "ok"
        for lg in r["legs"]:
            miss = lg["part"] == "missed"
            if miss and not lg["hits"]:
                continue  # la frustrada solo se dibuja si está afectada
            drew_missed |= miss
            p = lg["L"]["_path"]
            xs = [q[1] for q in p]; ys = [q[0] for q in p]
            ls = MISSED_LS if miss else (STAR_LS if kind == "STAR" else "-")
            if kind == "SID" and not miss:
                ax.plot(xs, ys, color=col, lw=1.6 if free else 2.6, alpha=.6 if free else .8,
                        zorder=5.6 if free else 6, path_effects=None if free else WS,
                        solid_capstyle="round", **kw)
                ax.plot(xs, ys, color="white", lw=.5 if free else .9, zorder=5.65 if free else 6.2, **kw)
            else:
                ax.plot(xs, ys, color=col, lw=1.0 if free else 1.5, alpha=.6 if free else .8, ls=ls,
                        zorder=5.6 if free else 6, path_effects=None if free else WS,
                        solid_capstyle="round", **kw)
            if free:
                continue
            for h in lg["hits"]:
                c2 = MAG if h["src"]["current"] else AMB
                drew.add(c2)
                for s in h["segs"]:
                    ax.plot([s[0][1], s[1][1]], [s[0][0], s[1][0]], color=c2,
                            lw=4 if c2 == MAG else 3.4, ls="-" if c2 == MAG else (0, (2, 1.2)),
                            zorder=6.5, solid_capstyle="round", **kw)
            k = len(p) // 2  # flecha de sentido en la mitad del tramo
            a, c = (p[k - 1], p[k]) if len(p) > 2 else (p[0], ((p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2))
            ax.add_patch(FancyArrowPatch((a[1], a[0]), (c[1], c[0]), arrowstyle="-|>", mutation_scale=11,
                                         color=col, lw=0, zorder=7.5, transform=tr))
            for f in (lg["L"]["from"], lg["L"]["to"]):
                if f.startswith("RW") or f not in r["apt"]["_w"]:
                    continue
                prev = fixes.get(f)
                role = r["P"].get("roles", {}).get(f)
                c_ = col if prev is None or prev[0] == AMB else prev[0]
                fixes[f] = (c_, role if role is not None else (prev[1] if prev else None), r["apt"]["_w"][f])
    for f, (col, role, p) in fixes.items():
        ax.plot(p[1], p[0], marker="^", ms=6, color="white", mec=col, mew=1.4, zorder=7.6, **kw)
        if role is None:
            continue
        ax.annotate(f + (f" ({role})" if role else ""), xy=(p[1], p[0]), xycoords=xc, xytext=(6, 5),
                    textcoords="offset points", ha="left", va="center", fontsize=7, color=col,
                    zorder=8, path_effects=WS)
    for apt in {id(r["apt"]): r["apt"] for r in res}.values():  # pista como referencia de dirección
        for rw in apt.get("runways", []):
            ends = {k: dms(v) for k, v in rw["ends"].items()}
            (n1, p1), (n2, p2) = list(ends.items())[:2]
            ax.plot([p1[1], p2[1]], [p1[0], p2[0]], color=RWY_COL, lw=2.6, solid_capstyle="butt", zorder=8, **kw)
            for n, p, off in ((n1, p1, (-9, -5)), (n2, p2, (9, 5))):
                ax.annotate(n, xy=(p[1], p[0]), xycoords=xc, xytext=off, textcoords="offset points",
                            ha="center", va="center", fontsize=8, weight="bold", color=RWY_COL,
                            zorder=9, path_effects=WS)
    if not res:
        return []
    st = {r["state"] for r in res}
    h = []
    if "now" in st or MAG in drew:
        h.append(Line2D([], [], color=MAG, lw=4, label="Procedimiento afectado (pluma actual)"))
    if "fc" in st or AMB in drew:
        h.append(Line2D([], [], color=AMB, lw=3.4, ls=(0, (2, 1.2)), label="Procedimiento afectado solo en pronóstico"))
    if "ok" in st:
        h.append(Line2D([], [], color=GRY, lw=1.0, label="Procedimiento libre (gris, sin placa)"))
    kinds = {r["P"]["kind"] for r in res}
    if "APP" in kinds:
        h.append(Line2D([], [], color=GRY, lw=1.5, label="APP: aproximación (línea simple)"))
    if "SID" in kinds:
        h.append(Line2D([], [], color=GRY, lw=2.6, label="SID: salida (línea doble)",
                        path_effects=[pe.Stroke(linewidth=2.6, foreground=GRY),
                                      pe.Stroke(linewidth=.9, foreground="white")]))
    if "STAR" in kinds:
        h.append(Line2D([], [], color=GRY, lw=1.5, ls=STAR_LS, label="STAR: llegada (raya larga)"))
    if drew_missed:
        h.append(Line2D([], [], color=MAG, lw=1.4, ls=MISSED_LS, label="Aprox. frustrada afectada"))
    names = sorted({rw["id"] for r in res for rw in r["apt"].get("runways", [])})
    if names:
        h.append(Line2D([], [], color=RWY_COL, lw=2.6, label="Pista " + ", ".join(names)))
    return h


def _anchor(r):
    """Punto donde va la placa: el primer tramo tocado por la pluma actual (o por el pronóstico)."""
    for want_current in (True, False):
        for lg in r["legs"]:
            for h in lg["hits"]:
                if h["src"]["current"] == want_current and h["segs"]:
                    a, b = h["segs"][0]
                    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return None


def badges(ax, res, xc, legend=None, avoid=(), avoid_areas=()):
    """Placas 'APP/SID/STAR + nombre + estado' solo para afectados o en pronóstico. Se colocan
    sin tapar la leyenda, textos del mapa, otras placas ni salirse del mapa.
    avoid: puntos (lat, lon) que tampoco deben quedar tapados (aeropuerto, volcán).
    avoid_areas: polígonos [(lat, lon)...] que se intentan dejar libres (ceniza, CTR/ATZ)."""
    from matplotlib.transforms import Bbox
    fig = ax.figure
    rnd = fig.canvas.get_renderer()
    taken = ([legend.get_window_extent(rnd)] if legend else []) + \
            [t.get_window_extent(rnd) for t in ax.texts if t.get_visible()]
    tr = ax.transData if xc == "data" else xc
    for q in avoid:
        x, y = tr.transform((q[1], q[0]))
        taken.append(Bbox([[x - 14, y - 14], [x + 14, y + 14]]))
    for poly in avoid_areas:
        if len(poly) >= 3:
            xy = tr.transform([(q[1], q[0]) for q in poly])
            taken.append(Bbox([[xy[:, 0].min(), xy[:, 1].min()], [xy[:, 0].max(), xy[:, 1].max()]]))
    box = ax.get_window_extent(rnd)
    # posiciones candidatas: anillos alrededor del punto (primero cerca y arriba)
    alt = [(0, 35)] + [(round(r * math.cos(math.radians(a))), round(r * math.sin(math.radians(a))))
                       for r in (45, 80, 120, 170, 230, 300) for a in range(90, 450, 30)]

    def score(bb):
        out = 0 if (bb.x0 >= box.x0 and bb.x1 <= box.x1 and bb.y0 >= box.y0 and bb.y1 <= box.y1) else 1e9
        ov = 0.0
        for t in taken:
            w = min(bb.x1, t.x1) - max(bb.x0, t.x0); h = min(bb.y1, t.y1) - max(bb.y0, t.y0)
            if w > 0 and h > 0:
                ov += w * h
        return out + ov

    items = []
    aff = [r for r in sorted(res, key=lambda r: r["state"] != "now") if r["state"] != "ok" and _anchor(r)]
    if len(aff) <= 4:
        for r in aff:
            items.append((_anchor(r), COL[r["state"]], f"{r['P']['kind']}  {label(r['P'])}\n{TAG[r['state']]}"))
    else:  # muchos afectados: una placa por tipo y estado, con los nombres
        groups = {}
        for r in aff:
            groups.setdefault((r["P"]["kind"], r["state"]), []).append(r)
        for (kind, state), rs in groups.items():
            names = [r["P"]["name"].replace(" RWY ", " ") if kind == "APP" else f"{r['P']['name']}/{r['P']['rwy']}"
                     for r in rs]
            rows = [", ".join(names[i:i + 3]) for i in range(0, min(len(names), 9), 3)]
            if len(names) > 9:
                rows[-1] += f" +{len(names) - 9}"
            items.append((_anchor(rs[0]), COL[state], f"{kind} ({len(rs)})  {TAG[state]}\n" + "\n".join(rows)))
    from matplotlib.transforms import Bbox as _B
    style = dict(xycoords=xc, textcoords="offset points", ha="center", va="center", fontsize=7.2,
                 weight="bold", zorder=21, linespacing=1.3, annotation_clip=False)
    for at, col, text in items:
        best = None
        for dx, dy in alt:  # se mide la placa sin la línea al punto (la línea siempre cruza la ceniza)
            t = ax.annotate(text, xy=(at[1], at[0]), xytext=(dx, dy), color=col, **style)
            e = t.get_window_extent(rnd)
            t.remove()
            bb = _B([[e.x0 - 6, e.y0 - 6], [e.x1 + 6, e.y1 + 6]])
            sc = score(bb)
            if best is None or sc < best[0]:
                best = (sc, (dx, dy), bb)
            if sc == 0:
                break
        ax.annotate(text, xy=(at[1], at[0]), xytext=best[1], color=col,
                    bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=col, lw=1.3, alpha=.95),
                    arrowprops=dict(arrowstyle="-", color=col, lw=.8), **style)
        taken.append(best[2])
