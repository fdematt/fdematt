#!/usr/bin/env python3
"""Genera assets/contributions.svg con el calendario de contribuciones real.

Lee las contribuciones de los últimos 12 meses desde la API GraphQL de GitHub
(incluye las privadas, de forma anónima, si el perfil tiene activada la opción
"Include private contributions on my profile") y dibuja:
  - un mapa de calor semana x día (azul: más brillante = más contribuciones)
  - una fila de barras con el total por semana, alineada con las columnas

Variables de entorno:
  GH_USERNAME  usuario de GitHub (por defecto: fdematt)
  GH_TOKEN     token con acceso a la API (en Actions basta GITHUB_TOKEN)
  OUTPUT_PATH  ruta de salida (por defecto: assets/contributions.svg)
Solo usa la librería estándar de Python.
"""
import json
import os
import urllib.request
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "fdematt")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUTPUT = Path(os.environ.get("OUTPUT_PATH", "assets/contributions.svg"))

# ---------------------------------------------------------------- estilo ----
SURFACE = "#191919"
BORDER = "#2a2a2a"
INK = "#efefef"          # texto principal
INK_2 = "#9c9c9c"        # texto secundario
EMPTY = "#262626"        # día sin contribuciones (se funde con el fondo)
# Rampa secuencial azul, validada contra el fondo oscuro (de menos a más)
LEVELS = {
    "NONE": EMPTY,
    "FIRST_QUARTILE": "#0f4a96",
    "SECOND_QUARTILE": "#1b64be",
    "THIRD_QUARTILE": "#338ced",
    "FOURTH_QUARTILE": "#84b9f3",
}
BAR = "#338ced"
FONT = "'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', monospace"

MESES = ["ene", "feb", "mar", "abr", "may", "jun",
         "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = {1: "lun", 3: "mié", 5: "vie"}  # índice 0 = domingo, como GitHub

CELL, GAP = 14, 3
STEP = CELL + GAP
WIDTH = 1000
GRID_X = 64
GRID_Y = 118
BARS_H = 46

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel weekday } }
      }
    }
  }
}"""


def fetch():
    if not TOKEN:
        raise SystemExit("Falta GH_TOKEN")
    body = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {TOKEN}",
                 "Content-Type": "application/json",
                 "User-Agent": "profile-contributions-svg"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"Error de la API: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def fecha_larga(d):
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


def build(cal):
    weeks = cal["weeks"]
    total = cal["totalContributions"]
    n_weeks = len(weeks)
    grid_w = n_weeks * STEP - GAP
    grid_h = 7 * STEP - GAP
    bars_y = GRID_Y + grid_h + 22
    legend_y = bars_y + BARS_H + 30
    height = legend_y + 34

    week_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    max_week = max(week_totals) or 1
    best = max((d for w in weeks for d in w["contributionDays"]),
               key=lambda d: d["contributionCount"])

    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
             f'viewBox="0 0 {WIDTH} {height}" role="img" '
             f'aria-label="Contribuciones de {escape(USERNAME)} en los últimos 12 meses: {total}">')
    o.append(f"""<style>
  .t {{ font-family: {FONT}; }}
  .m {{ font-family: {MONO}; }}
  .c {{ animation: in .5s ease-out both; }}
  .b {{ transform-box: fill-box; transform-origin: bottom;
        animation: grow .6s cubic-bezier(.25,.1,.25,1) both; }}
  .scan {{ animation: scan 9s linear 2.2s infinite; opacity: 0; }}
  @keyframes in {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  @keyframes grow {{ from {{ transform: scaleY(0); }} to {{ transform: scaleY(1); }} }}
  @keyframes scan {{ 0% {{ transform: translateX(0); opacity: 0; }} 5% {{ opacity: .55; }}
                     95% {{ opacity: .55; }} 100% {{ transform: translateX({grid_w}px); opacity: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .c, .b {{ animation: none; opacity: 1; transform: none; }} .scan {{ display: none; }} }}
</style>""")
    o.append(f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" '
             f'fill="{SURFACE}" stroke="{BORDER}"/>')

    # Encabezado: título + cifra principal
    o.append(f'<text class="t" x="{GRID_X}" y="44" fill="{INK_2}" font-size="14" '
             f'letter-spacing="1.5">ACTIVIDAD EN GITHUB · ÚLTIMOS 12 MESES</text>')
    o.append(f'<text class="t" x="{GRID_X}" y="84" fill="{INK}" font-size="32" font-weight="600">'
             f'{total}<tspan fill="{INK_2}" font-size="16" font-weight="400" dx="10">'
             f'{"contribución" if total == 1 else "contribuciones"}</tspan></text>')
    if best["contributionCount"] > 0:
        bd = date.fromisoformat(best["date"])
        o.append(f'<text class="t" x="{GRID_X + grid_w}" y="84" fill="{INK_2}" font-size="13" '
                 f'text-anchor="end">Día más activo: <tspan fill="{INK}">{fecha_larga(bd)}</tspan>'
                 f' · {plural(best["contributionCount"], "contribución", "contribuciones")}</text>')

    # Meses (arriba de la columna donde empieza cada mes)
    last_month = None
    for i, w in enumerate(weeks):
        first = date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_month:
            last_month = first.month
            if i <= n_weeks - 3:
                o.append(f'<text class="t" x="{GRID_X + i * STEP}" y="{GRID_Y - 8}" '
                         f'fill="{INK_2}" font-size="11">{MESES[first.month - 1]}</text>')
    # Días
    for idx, lbl in DIAS.items():
        o.append(f'<text class="t" x="{GRID_X - 10}" y="{GRID_Y + idx * STEP + CELL - 3}" '
                 f'fill="{INK_2}" font-size="11" text-anchor="end">{lbl}</text>')

    # Mapa de calor
    for i, w in enumerate(weeks):
        delay = 0.15 + i * 0.022
        for d in w["contributionDays"]:
            x = GRID_X + i * STEP
            y = GRID_Y + d["weekday"] * STEP
            color = LEVELS.get(d["contributionLevel"], EMPTY)
            dd = date.fromisoformat(d["date"])
            tip = f'{fecha_larga(dd)}: {plural(d["contributionCount"], "contribución", "contribuciones")}'
            o.append(f'<rect class="c" style="animation-delay:{delay:.3f}s" x="{x}" y="{y}" '
                     f'width="{CELL}" height="{CELL}" rx="3" fill="{color}">'
                     f'<title>{escape(tip)}</title></rect>')

    # Barrido animado sobre la cuadrícula
    o.append(f'<rect class="scan" x="{GRID_X - 2}" y="{GRID_Y - 2}" width="2" '
             f'height="{grid_h + 4}" rx="1" fill="{INK}"/>')

    # Barras: total por semana (misma columna que el mapa de calor)
    o.append(f'<text class="t" x="{GRID_X - 10}" y="{bars_y + BARS_H - 2}" fill="{INK_2}" '
             f'font-size="11" text-anchor="end">sem.</text>')
    o.append(f'<line x1="{GRID_X}" x2="{GRID_X + grid_w}" y1="{bars_y + BARS_H + 0.5}" '
             f'y2="{bars_y + BARS_H + 0.5}" stroke="{BORDER}"/>')
    for i, t in enumerate(week_totals):
        if t == 0:
            continue
        h = max(3, round(BARS_H * t / max_week))
        x = GRID_X + i * STEP + 2
        delay = 0.6 + i * 0.022
        o.append(f'<rect class="b" style="animation-delay:{delay:.3f}s" x="{x}" '
                 f'y="{bars_y + BARS_H - h}" width="{CELL - 4}" height="{h}" rx="2" fill="{BAR}">'
                 f'<title>Semana del {fecha_larga(date.fromisoformat(weeks[i]["contributionDays"][0]["date"]))}: '
                 f'{plural(t, "contribución", "contribuciones")}</title></rect>')
    o.append(f'<text class="m" x="{GRID_X - 10}" y="{bars_y + 9}" fill="{INK_2}" '
             f'font-size="11" text-anchor="end">{max_week}</text>')

    # Leyenda + fecha de actualización
    lx = GRID_X + grid_w - (5 * STEP - GAP) - 40
    o.append(f'<text class="t" x="{lx - 8}" y="{legend_y + 11}" fill="{INK_2}" font-size="11" '
             f'text-anchor="end">Menos</text>')
    for k, key in enumerate(LEVELS):
        o.append(f'<rect x="{lx + k * STEP}" y="{legend_y}" width="{CELL}" height="{CELL}" '
                 f'rx="3" fill="{LEVELS[key]}"/>')
    o.append(f'<text class="t" x="{lx + 5 * STEP + 4}" y="{legend_y + 11}" fill="{INK_2}" '
             f'font-size="11">Más</text>')
    hoy = datetime.now(timezone.utc).date()
    o.append(f'<text class="t" x="{GRID_X}" y="{legend_y + 11}" fill="{INK_2}" font-size="11">'
             f'Incluye repositorios privados · actualizado el {fecha_larga(hoy)}</text>')
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    svg = build(fetch())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"Escrito {OUTPUT} ({len(svg):,} bytes)")
