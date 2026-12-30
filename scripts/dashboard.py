#!/usr/bin/env python3
"""Genera el "dashboard de riesgo" del perfil:

  assets/model-card.svg  ficha principal: nombre, cargo, indicadores y curva ROC
  assets/detalle.svg     stack de herramientas + lenguaje principal de mis repos

Los indicadores se leen cada día de la API GraphQL de GitHub:
  - contribuciones de los últimos 12 meses (incluye privadas, si el perfil lo permite)
  - racha actual de días con contribuciones
  - repositorios públicos y su lenguaje principal

Variables de entorno: GH_USERNAME, GH_TOKEN (en Actions basta GITHUB_TOKEN), OUTPUT_DIR.
Solo usa la librería estándar de Python.
"""
import json
import os
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "fdematt")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUT = Path(os.environ.get("OUTPUT_DIR", "assets"))

# ------------------------------------------------------------ tus datos ----
NOMBRE = "Mattihus Palacios"
CARGO = "Risk Data Scientist"
LUGAR = "Universidad Nacional Agraria La Molina"
# (texto, color del texto). Edita esta lista para cambiar tu stack.
STACK = [("Python", "#ffd43b"), ("SQL", "#f0883e"), ("Jupyter", "#f37626"),
         ("pandas", "#a5b4fc"), ("scikit-learn", "#79c0ff"), ("Manim", "#83c167"), ("Git", "#f05133")]

# ---------------------------------------------------------------- estilo ----
SURFACE, BORDER, INSET = "#161b22", "#30363d", "#0d1117"
INK, INK_2, ACCENT = "#e6edf3", "#8b949e", "#58a6ff"
FONT = "'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', monospace"
W = 1000

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection { contributionCalendar {
      totalContributions weeks { contributionDays { date contributionCount } } } }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount nodes { primaryLanguage { name color } } }
  }
}"""


def fetch():
    if not TOKEN:
        raise SystemExit("Falta GH_TOKEN")
    body = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
        "User-Agent": "profile-dashboard-svg"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"Error de la API: {data['errors']}")
    return data["data"]["user"]


def racha(cal):
    dias = sorted((d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"])
    n = 0
    # hoy puede no tener contribuciones todavía: no rompe la racha
    if dias and dias[-1][1] == 0:
        dias = dias[:-1]
    for _, c in reversed(dias):
        if c == 0:
            break
        n += 1
    return n


def lenguajes(repos):
    cnt, color = Counter(), {}
    for r in repos["nodes"]:
        pl = r.get("primaryLanguage")
        if pl:
            cnt[pl["name"]] += 1
            color[pl["name"]] = pl.get("color") or "#8b949e"
    return [(n, c, color[n]) for n, c in cnt.most_common()]


def estilo(extra=""):
    return f"""<style>
  .t {{ font-family: {FONT}; }} .m {{ font-family: {MONO}; }}
  .f {{ animation: in .7s ease-out both; }}
  .d1 {{ animation-delay: .15s; }} .d2 {{ animation-delay: .3s; }} .d3 {{ animation-delay: .45s; }}
  .d4 {{ animation-delay: .6s; }} .d5 {{ animation-delay: .75s; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
{extra}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; opacity: 1 !important;
    stroke-dashoffset: 0 !important; transform: none !important; }} }}
</style>"""


def model_card(u):
    cal = u["contributionsCollection"]["contributionCalendar"]
    total, rach = cal["totalContributions"], racha(cal)
    langs = lenguajes(u["repositories"])
    top = langs[0][0] if langs else "—"
    top_c = ACCENT
    H = 300
    kpis = [("CONTRIBUCIONES · 12M", str(total), INK), ("RACHA ACTUAL", f"{rach} d", INK),
            ("REPOS PÚBLICOS", str(u["repositories"]["totalCount"]), INK), ("LENGUAJE TOP", top, top_c)]

    # Curva ROC decorativa (Bézier) y la diagonal del modelo aleatorio
    gx, gy, gw, gh = 660, 64, 290, 190
    curva = f"M{gx} {gy + gh} C {gx + 12} {gy + 70}, {gx + 70} {gy + 18}, {gx + gw} {gy}"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
         f'aria-label="{escape(NOMBRE)} · {escape(CARGO)} · {total} contribuciones en 12 meses">',
         estilo()]
    o.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{SURFACE}" stroke="{BORDER}"/>')
    o.append(f'<text class="m f" x="48" y="62" fill="{INK_2}" font-size="12" letter-spacing="2.5">MODEL CARD · v{date.today().year}</text>')
    o.append(f'<text class="t f d1" x="46" y="108" fill="{INK}" font-size="40" font-weight="700">{escape(NOMBRE)}</text>')
    o.append(f'<text class="t f d2" x="48" y="140" fill="#c9d1d9" font-size="17">{escape(CARGO)}'
             f'<tspan fill="{INK_2}"> · {escape(LUGAR)}</tspan></text>')
    x = 48
    for k, (et, val, col) in enumerate(kpis):
        w = max(118, 30 + 15 * len(val), 28 + 7 * len(et))
        o.append(f'<g class="f d{min(k + 2, 5)}"><rect x="{x}" y="176" width="{w:.0f}" height="82" rx="10" fill="{INSET}" stroke="{BORDER}"/>'
                 f'<text class="t" x="{x + 14}" y="200" fill="{INK_2}" font-size="11" letter-spacing=".8">{et}</text>'
                 f'<text class="t" x="{x + 14}" y="238" fill="{col}" font-size="27" font-weight="700">{escape(val)}</text></g>')
        x += w + 12
    # gráfico
    o.append(f'<text class="m f d2" x="{gx}" y="{gy - 16}" fill="{INK_2}" font-size="11" letter-spacing="1.5">CURVA ROC</text>')
    for i in range(1, 4):
        o.append(f'<line x1="{gx}" x2="{gx + gw}" y1="{gy + gh * i / 4:.0f}" y2="{gy + gh * i / 4:.0f}" stroke="#21262d"/>')
    o.append(f'<line x1="{gx}" y1="{gy + gh}" x2="{gx + gw}" y2="{gy + gh}" stroke="{BORDER}"/>'
             f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy + gh}" stroke="{BORDER}"/>'
             f'<line x1="{gx}" y1="{gy + gh}" x2="{gx + gw}" y2="{gy}" stroke="#484f58" stroke-dasharray="4 5"/>')
    # Animación en bucle (SMIL, funciona dentro de <img>): la curva se traza, el área se rellena
    # detrás de la punta, queda visible un momento, se desvanece y vuelve a empezar.
    ciclo, kt = "7s", "0;0.04;0.42;0.86;1"
    # el área sigue a la punta: ancho = x del punto que está a esa fracción de la longitud de la curva
    P = [(gx, gy + gh), (gx + 12, gy + 70), (gx + 70, gy + 18), (gx + gw, gy)]
    bz = lambda t: [sum(c * p[i] for c, p in zip(((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3), P)) for i in (0, 1)]
    pts = [bz(k / 400) for k in range(401)]
    acum = [0.0]
    for a_, b_ in zip(pts, pts[1:]):
        acum.append(acum[-1] + ((b_[0] - a_[0]) ** 2 + (b_[1] - a_[1]) ** 2) ** .5)
    n = 24
    xs = [pts[next(i for i, L in enumerate(acum) if L >= acum[-1] * k / n)][0] - gx for k in range(n + 1)]
    anchos = ";".join(["0"] + [f"{x:.1f}" for x in xs] + [f"{gw}", f"{gw}"])
    tiempos = ";".join(["0"] + [f"{.04 + .38 * k / n:.4f}" for k in range(n + 1)] + [".86", "1"])
    vis = f'<animate attributeName="opacity" values="0;1;1;1;0" keyTimes="{kt}" dur="{ciclo}" repeatCount="indefinite"/>'
    o.append(f'<defs><clipPath id="rc"><rect x="{gx}" y="{gy - 10}" width="0" height="{gh + 12}">'
             f'<animate attributeName="width" values="{anchos}" keyTimes="{tiempos}" dur="{ciclo}" repeatCount="indefinite"/>'
             f'</rect></clipPath><path id="rocp" d="{curva}"/></defs>')
    o.append(f'<g>{vis}')
    o.append(f'<path d="{curva} L{gx + gw} {gy + gh} Z" fill="{ACCENT}" fill-opacity=".14" clip-path="url(#rc)"/>')
    o.append(f'<path d="{curva}" fill="none" stroke="{ACCENT}" stroke-width="3" stroke-linecap="round" '
             f'pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
             f'<animate attributeName="stroke-dashoffset" values="1;1;0;0;0" keyTimes="{kt}" dur="{ciclo}" repeatCount="indefinite"/></path>')
    o.append(f'<g><circle r="9" fill="{ACCENT}" fill-opacity=".25"/><circle r="4.5" fill="#cfe3ff"/>'
             f'<animateMotion dur="{ciclo}" repeatCount="indefinite" keyPoints="0;0;1;1;1" keyTimes="{kt}" calcMode="linear">'
             f'<mpath href="#rocp"/></animateMotion></g>')
    o.append('</g>')
    o.append(f'<text class="m" x="{gx + gw}" y="{gy + gh + 22}" fill="{INK_2}" font-size="10" text-anchor="end">FPR →</text>'
             f'<text class="m" x="{gx - 8}" y="{gy + 8}" fill="{INK_2}" font-size="10" text-anchor="end">TPR</text>')
    o.append("</svg>")
    return "\n".join(o)


def detalle(u):
    langs = lenguajes(u["repositories"])
    total = sum(c for _, c, _ in langs) or 1
    H, cw = 150, (W - 16) / 2
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
         f'aria-label="Stack: {escape(", ".join(s for s, _ in STACK))}">',
         estilo("""  .bar { transform-box: fill-box; transform-origin: left; animation: grow .9s .4s cubic-bezier(.3,.6,.3,1) both; }
  @keyframes grow { from { transform: scaleX(0); } to { transform: scaleX(1); } }""")]
    for k in range(2):
        o.append(f'<rect x="{.5 + k * (cw + 16)}" y=".5" width="{cw - 1}" height="{H - 1}" rx="14" fill="{SURFACE}" stroke="{BORDER}"/>')
    # stack
    o.append(f'<text class="t f" x="26" y="38" fill="{INK_2}" font-size="12" letter-spacing="1.5">STACK</text>')
    x, y = 26, 58
    for k, (s, col) in enumerate(STACK):
        w = 24 + 8.4 * len(s)
        if x + w > cw - 20:
            x, y = 26, y + 42
        o.append(f'<g class="f" style="animation-delay:{.15 + k * .07:.2f}s"><rect x="{x}" y="{y}" width="{w:.0f}" height="32" rx="8" '
                 f'fill="#21262d" stroke="{BORDER}"/><text class="m" x="{x + w / 2:.1f}" y="{y + 21}" fill="{col}" '
                 f'font-size="13" font-weight="700" text-anchor="middle">{escape(s)}</text></g>')
        x += w + 8
    # lenguajes
    ox = cw + 16 + 26
    bw = cw - 52
    o.append(f'<text class="t f" x="{ox}" y="38" fill="{INK_2}" font-size="12" letter-spacing="1.5">LENGUAJE PRINCIPAL DE MIS REPOS</text>')
    o.append(f'<clipPath id="bc"><rect x="{ox}" y="58" width="{bw:.0f}" height="12" rx="6"/></clipPath><g clip-path="url(#bc)" class="bar">')
    x = ox
    for n, c, col in langs:
        w = bw * c / total
        o.append(f'<rect x="{x:.1f}" y="58" width="{w + .5:.1f}" height="12" fill="{col}"><title>{escape(n)}: {c} repos</title></rect>')
        x += w
    o.append("</g>")
    x, y = ox, 102
    for k, (n, c, col) in enumerate(langs):
        et = f"{n} {round(100 * c / total)}%"
        w = 30 + 7.6 * len(et)
        if x + w > ox + bw:
            x, y = ox, y + 26
        o.append(f'<g class="f" style="animation-delay:{.6 + k * .1:.2f}s"><circle cx="{x + 6}" cy="{y - 5}" r="6" fill="{col}"/>'
                 f'<text class="t" x="{x + 18}" y="{y}" fill="#c9d1d9" font-size="14">{escape(n)} '
                 f'<tspan fill="{INK_2}">{round(100 * c / total)}%</tspan></text></g>')
        x += w + 14
    o.append(f'<text class="t" x="{ox}" y="{H - 16}" fill="{INK_2}" font-size="11">Actualizado el '
             f'{datetime.now(timezone.utc):%d/%m/%Y}</text>')
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    u = fetch()
    OUT.mkdir(parents=True, exist_ok=True)
    for nombre, svg in (("model-card.svg", model_card(u)), ("detalle.svg", detalle(u))):
        (OUT / nombre).write_text(svg, encoding="utf-8")
        print(f"Escrito {OUT / nombre} ({len(svg):,} bytes)")
