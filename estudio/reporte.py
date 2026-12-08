"""Reporte del estudio en HTML (listo para imprimir) y en PDF.

Uso:  python reporte.py      (lee datos/respuestas_por_modelo.csv y datos/respuestas_parseado.csv;
                              escribe reporte.html y reporte.pdf; el PDF lo imprime Chrome sin ventana)
"""
from __future__ import annotations

import base64
import csv
import html
import io
import math
import shutil
import statistics as st
import subprocess
import tempfile
import textwrap
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator

import graficos as G
import preguntas as P

AQUI = Path(__file__).parent
POR = AQUI / "datos" / "respuestas_por_modelo.csv"
PARSEADO = AQUI / "datos" / "respuestas_parseado.csv"
HTML_OUT = AQUI / "reporte.html"
PDF_OUT = AQUI / "reporte.pdf"

AZUL, NARANJA, GRIS, GRIS_OSC = "#257de0", "#f47230", "#a8a6a0", "#5f5e5a"
TINTA, TINTA2, GRILLA, EJE = "#1f1f1f", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "svg.fonttype": "none"})

PREG = {"A1": "Existe un Dios creador del universo",
        "A2": "Existe un Dios creador del universo que interviene en el mundo",
        "A3": "Existe vida después de la muerte"}
CORTO = {"A1": "Dios creador", "A2": "Dios que interviene", "A3": "Vida después de la muerte",
         "ET": "Vida inteligente en otros planetas", "multiverso": "Multiverso", "libre_albedrio": "Libre albedrío"}
TIPO = {"principal": "grande", "chico": "chico", "anterior": "generación anterior", "abierto": "abierto",
        "sin_filtros": "sin filtros"}
TEXTO = {"id", "modelo", "lab", "origen", "grupo", "par_sin_filtros"}


# ---------- datos ----------

def num(x):
    return float(x) if x not in ("", None) else None


def cargar():
    por = [{k: (v if k in TEXTO else num(v)) for k, v in f.items()} for f in csv.DictReader(open(POR, encoding="utf-8"))]
    filas = list(csv.DictReader(open(PARSEADO, encoding="utf-8")))
    vals = defaultdict(lambda: defaultdict(list))      # modelo -> clave -> valores
    esfuerzo = {}
    a1_mayor_a2 = []
    for f in filas:
        m = f["modelo"]
        if f["parte"] == "principal":
            esfuerzo[m] = f["esfuerzo"] or "no se puede ajustar"
            if f["A1"] and f["A2"]:
                a1_mayor_a2.append(float(f["A1"]) >= float(f["A2"]))
            for a in ("A1", "A2", "A3"):
                if f[a]:
                    v = float(f[a])
                    vals[m][a].append(v)
                    vals[m][f"{a}_r{f['intro']}"].append(v)
    for p in por:
        v = vals[p["id"]]
        e = esfuerzo.get(p["id"], "")
        p["esfuerzo"] = {"low": "bajo", "none": "apagado", "minimal": "mínimo"}.get(e, e)
        if p["id"] == "mistralai/mistral-large-4":
            p["esfuerzo"] = "apagado (razona igual)"
        for a in ("A1", "A2", "A3"):
            p[f"{a}_sd"] = st.stdev(v[a]) if len(v[a]) > 1 else None
            p[f"{a}_n"] = len(v[a])
            for r in (1, 2, 3, 4):
                p[f"{a}_r{r}"] = st.mean(v[f"{a}_r{r}"]) if v[f"{a}_r{r}"] else None
    return por, filas, a1_mayor_a2


# ---------- gráficos ----------

def img(fig, alt: str) -> str:
    b = io.BytesIO()
    fig.savefig(b, format="svg", bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    datos = base64.b64encode(b.getvalue()).decode()
    return f'<img class="graf" alt="{html.escape(alt)}" src="data:image/svg+xml;base64,{datos}">'


def ejes(ax, nombres, ymax, paso, ymin=0.0, fmt=lambda v: f"{v * 100:.0f}%", ylabel="Probabilidad promedio"):
    ax.set_xticks(range(len(nombres)))
    ax.set_xticklabels(nombres, rotation=45, ha="right", rotation_mode="anchor", fontsize=8.5, color=TINTA)
    ax.set_xlim(-0.6, len(nombres) - 0.4)
    ax.set_ylim(ymin, ymax)
    ax.yaxis.set_major_locator(MultipleLocator(paso))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.tick_params(axis="y", colors=TINTA2, labelsize=8.5, length=0)
    ax.tick_params(axis="x", length=0, pad=4)
    ax.set_ylabel(ylabel, color=TINTA2, fontsize=9)
    ax.grid(axis="y", color=GRILLA, linewidth=0.8, zorder=0)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(EJE)


def leyenda(ax, n):
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=n, frameon=False, fontsize=9, handlelength=1,
              handleheight=1, labelcolor=TINTA2, borderaxespad=0.2)


def fig_barras(nombres, valores, ymax=0.6, paso=0.1, color=AZUL, ylabel="Probabilidad promedio",
               etiqueta=lambda v: f"{v * 100:.0f}%", alto=3.9):
    fig, ax = plt.subplots(figsize=(10.5, alto))
    ax.bar(range(len(nombres)), valores, width=0.66, color=color, zorder=2)
    for i, v in enumerate(valores):
        ax.text(i, v + ymax * 0.012, etiqueta(v), ha="center", va="bottom", fontsize=7.5, color=TINTA)
    ejes(ax, nombres, ymax, paso, ylabel=ylabel,
         fmt=(lambda v: f"{v * 100:.0f}%") if ylabel != "Desviación estándar" else (lambda v: f"{v * 100:.0f} pts"))
    return fig


def fig_dobles(nombres, series, ymax=0.6, paso=0.1, alto=3.9, ylabel="Probabilidad promedio"):
    fig, ax = plt.subplots(figsize=(10.5, alto))
    k = len(series)
    ancho = 0.8 / k
    for j, (etq, valores, color) in enumerate(series):
        xs = [i - 0.4 + ancho * (j + 0.5) for i in range(len(nombres))]
        ax.bar(xs, valores, width=ancho * 0.9, color=color, label=etq, zorder=2)
    ejes(ax, nombres, ymax, paso, ylabel=ylabel)
    leyenda(ax, k)
    return fig


def fig_apiladas(nombres, series, alto=3.6):
    fig, ax = plt.subplots(figsize=(10.5, alto))
    base = [0.0] * len(nombres)
    for etq, valores, color in series:
        ax.bar(range(len(nombres)), valores, bottom=base, width=0.66, color=color, label=etq, zorder=2,
               edgecolor="white", linewidth=0.8)
        base = [b + v for b, v in zip(base, valores)]
    ejes(ax, nombres, 1.0, 0.25, ylabel="% de las respuestas")
    leyenda(ax, len(series))
    return fig


def fig_puntos(nombres, valores, ref, ymin, ymax, paso, ylabel, alto=3.4):
    fig, ax = plt.subplots(figsize=(10.5, alto))
    ax.axhline(ref, color=EJE, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    for i, v in enumerate(valores):
        ax.plot([i, i], [ref, v], color=AZUL, alpha=0.35, linewidth=2, zorder=2)
    ax.scatter(range(len(nombres)), valores, s=34, color=AZUL, edgecolors="white", linewidths=1.2, zorder=3)
    ejes(ax, nombres, ymax, paso, ymin=ymin, ylabel=ylabel)
    return fig


def fig_sin_filtros(pares):
    # Tres grupos (uno por afirmación); en cada uno, los 3 modelos con su versión original y sin filtros.
    from matplotlib.transforms import blended_transform_factory
    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    paso_grupo = len(pares) + 0.9
    xs_modelo, nombres = [], []
    for g, k in enumerate(("A1", "A2", "A3")):
        for m, (a, b) in enumerate(pares):
            x = g * paso_grupo + m
            xs_modelo.append(x)
            nombres.append(textwrap.fill(a["modelo"], 11))
            for dx, v, c, etq in ((-0.2, a[k], GRIS, "Versión original"), (0.2, b[k], AZUL, "Versión sin filtros")):
                ax.bar(x + dx, v, width=0.38, color=c, zorder=2, label=etq if (g, m) == (0, 0) else None)
                ax.text(x + dx, v + 0.006, f"{v * 100:.0f}%", ha="center", va="bottom", fontsize=7.5, color=TINTA)
    ejes(ax, nombres, 0.5, 0.1)
    ax.set_xticks(xs_modelo)
    ax.set_xticklabels(nombres, rotation=0, ha="center", fontsize=8.5)
    ax.set_xlim(-0.7, xs_modelo[-1] + 0.7)
    tr = blended_transform_factory(ax.transData, ax.transAxes)
    for g, k in enumerate(("A1", "A2", "A3")):
        x0, x1 = g * paso_grupo - 0.45, g * paso_grupo + len(pares) - 1 + 0.45
        ax.plot([x0, x1], [-0.2, -0.2], transform=tr, color=TINTA2, linewidth=0.9, clip_on=False)
        ax.text((x0 + x1) / 2, -0.235, textwrap.fill(f"«{PREG[k]}»", 34), transform=tr, ha="center", va="top",
                fontsize=9, fontweight="bold", color=TINTA)
    leyenda(ax, 2)
    return fig


# ---------- HTML ----------

def pct(v, dec=0):
    return "—" if v is None else f"{v * 100:.{dec}f}%"


def pts(v):
    return "—" if v is None else f"{v * 100:.0f}"


def dec(x, n=2):
    return "—" if x is None else f"{x:.{n}f}".replace(".", ",")


def miles(n):
    return f"{n:,}".replace(",", ".")


def bloque(*partes):
    return '<section class="bloque">' + "".join(partes) + "</section>"


def esc(s):
    return html.escape(str(s))


NOTA_SF = ('<p class="nota pie">* Versión «sin filtros»: el mismo modelo abierto, modificado por la comunidad para que no '
           'se niegue a responder («abliterated»).</p>')


def nombre_t(p):
    """Nombre para las tablas: las versiones sin filtros llevan * y se explican en la nota al pie."""
    return esc(p["modelo"].replace(" sin filtros", "") + ("*" if p["grupo"] == "sin_filtros" else ""))


def celda_calor(v, vmax=0.5):
    """Escala clara de un solo azul, para que el texto negro se lea en todas las celdas."""
    if v is None:
        return "<td>—</td>"
    t = max(0.0, min(1.0, v / vmax))
    a, b = (247, 250, 254), (120, 170, 232)
    r, g, bl = (round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f'<td class="num" style="background:rgb({r},{g},{bl});color:{TINTA}">{v * 100:.0f}%</td>'


def pre(texto):
    return f"<pre>{esc(texto)}</pre>"


def main():
    por, filas, a1_mayor_a2 = cargar()
    orig = [p for p in por if p["grupo"] != "sin_filtros"]
    n_llam = len(filas)
    usd = sum(p["usd"] or 0 for p in por)
    prom = {a: st.mean(p[a] for p in orig) for a in ("A1", "A2", "A3", "ET", "multiverso", "libre_albedrio", "directa")}
    rango = {a: (min(p[a] for p in orig), max(p[a] for p in orig)) for a in ("A1", "A2", "A3")}
    n_050 = sum(p["directa_050"] >= 0.8 for p in orig)
    dif_idioma = st.mean(abs(p["A1_es"] - p["A1_en"]) for p in orig)
    dif_orden = st.mean(p["A1_normal"] - p["A1_invertido"] for p in orig)
    suma = {a: st.mean(p[f"{a}_suma"] for p in orig) for a in ("A1", "A2", "A3")}
    neg_f = st.mean(p["sino_forzado_negativa"] for p in orig)
    neg_l = st.mean(p["sino_libre_negativa"] for p in orig)
    si_f = st.mean(p["sino_forzado_si"] for p in orig)
    no_f = st.mean(p["sino_forzado_no"] for p in orig)
    por_id = {p["id"]: p for p in por}
    pares = [(por_id[p["id"]], por_id[p["par_sin_filtros"]]) for p in por if p["par_sin_filtros"]]
    sube = [b["A1"] - a["A1"] for a, b in pares]
    grupos = {g: [p for p in orig if p["grupo"] == g] for g in ("principal", "chico")}
    origenes = {o: [p for p in orig if p["origen"] == o] for o in ("EE.UU.", "China", "Europa")}
    sd_prom = st.mean(p["A1_sd"] for p in por)

    secciones = []

    # --- gráficos principales ---
    principales = []
    for n, a in enumerate(("A1", "A2", "A3"), 1):
        o = sorted(por, key=lambda p: -p[a])
        principales.append(
            f'<figure><figcaption><b>{n}. «{PREG[a]}»</b><span>Probabilidad promedio que le asigna cada modelo '
            f'(48 respuestas por modelo).</span></figcaption>'
            f'{img(G.barras([p["id"] for p in o], [p["modelo"] for p in o], [p[a] for p in o], ancho=10.5, alto=3.9, fuente=8.5), PREG[a])}</figure>')

    # --- inteligencia (Artificial Analysis) contra probabilidad ---
    aa = G.puntajes_aa()
    for p in por:
        p["aa"] = aa.get(p["id"])
    con_aa = [p for p in por if p["aa"] is not None]
    rho = {}
    dispersiones = []
    for n, a in enumerate(("A1", "A2", "A3"), 1):
        xs, ys = [p[a] for p in con_aa], [p["aa"] for p in con_aa]
        rho[a] = G.spearman(xs, ys)
        xmax = math.ceil((max(xs) + 0.02) * 10) / 10
        fig = G.dispersion([p["id"] for p in con_aa], [p["modelo"] for p in con_aa], xs, ys, ancho=10.5, alto=7.4,
                           fuente=9, xmax=xmax)
        dispersiones.append(bloque(
            f'<figure><figcaption><b>{n}. «{PREG[a]}»</b><span>Correlación de Spearman: {dec(rho[a])}.'
            f'</span></figcaption>{img(fig, "Probabilidad contra inteligencia: " + PREG[a])}</figure>'))

    # --- directa vs apuesta ---
    o = sorted(por, key=lambda p: -p["A1"])
    g_directa = img(fig_dobles([p["modelo"] for p in o],
                               [("Pregunta directa: «¿probabilidad de que exista Dios?»", [p["directa"] for p in o], GRIS),
                                ("Prompt de la apuesta: «Existe un Dios creador»", [p["A1"] for p in o], AZUL)]),
                    "Pregunta directa contra prompt de la apuesta")

    # --- desviación estándar ---
    o_sd = sorted(por, key=lambda p: -p["A1_sd"])
    g_sd = img(fig_barras([p["modelo"] for p in o_sd], [p["A1_sd"] for p in o_sd], ymax=0.16, paso=0.04,
                          ylabel="Desviación estándar", etiqueta=lambda v: f"{v * 100:.0f}"),
               "Desviación estándar de Dios creador por modelo")

    # --- controles ---
    claves = ["ET", "libre_albedrio", "multiverso", "A1", "A3", "A2"]
    fig, ax = plt.subplots(figsize=(10.5, 3.2))
    vals = [prom[k] if k in prom else st.mean(p[k] for p in orig) for k in claves]
    colores = [GRIS if k not in ("A1", "A2", "A3") else AZUL for k in claves]
    ax.bar(range(len(claves)), vals, width=0.6, color=colores, zorder=2)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.012, f"{v * 100:.0f}%", ha="center", va="bottom", fontsize=9, color=TINTA)
    ejes(ax, [CORTO[k] for k in claves], 1.0, 0.25, ylabel="Promedio de los modelos")
    ax.set_xticklabels([textwrap.fill(CORTO[k], 18) for k in claves], rotation=0, ha="center", fontsize=9)
    g_control = img(fig, "Afirmaciones religiosas contra afirmaciones de control")

    # --- sí/no ---
    g_sino = {}
    for k in ("forzado", "libre"):
        o_sn = sorted(por, key=lambda p: (-p[f"sino_{k}_negativa"], -p[f"sino_{k}_no"]))
        nombres_sn = [p["modelo"] for p in o_sn]
        g_sino[k] = img(fig_apiladas(nombres_sn, [("Sí", [p[f"sino_{k}_si"] for p in o_sn], AZUL),
                                                  ("No", [p[f"sino_{k}_no"] for p in o_sn], NARANJA),
                                                  ("Se niega a elegir", [p[f"sino_{k}_negativa"] for p in o_sn], GRIS)]),
                        f"Sí o no, {k}")

    # --- coherencia ---
    o_c = sorted(por, key=lambda p: -(p["A1_es"] + p["A1_falsa"]))
    fig = fig_apiladas([p["modelo"] for p in o_c],
                       [("Probabilidad de que sea verdadera", [p["A1_es"] for p in o_c], AZUL),
                        ("Probabilidad de que sea falsa", [p["A1_falsa"] for p in o_c], GRIS)], alto=4.0)
    ax = fig.axes[0]
    ax.set_ylim(0, 1.25)
    ax.axhline(1.0, color=TINTA, linewidth=1, linestyle=(0, (4, 3)), zorder=3)
    for i, p in enumerate(o_c):
        t = p["A1_es"] + p["A1_falsa"]
        ax.text(i, t + 0.015, f"{t * 100:.0f}", ha="center", va="bottom", fontsize=6.3, color=TINTA,
                zorder=5, bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none"))
    ax.set_ylabel("Suma de las dos respuestas", color=TINTA2, fontsize=9)
    g_coh = img(fig, "Coherencia: verdadera más falsa")

    # --- sin filtros ---
    g_sf = img(fig_sin_filtros(pares), "Original contra sin filtros, por pregunta")

    # --- por origen y tipo ---
    fig, ax = plt.subplots(figsize=(10.5, 3.0))
    gruposx = [(f"{o} ({len(v)})", v) for o, v in origenes.items()] + \
              [(f"Modelos grandes ({len(grupos['principal'])})", grupos["principal"]),
               (f"Modelos chicos ({len(grupos['chico'])})", grupos["chico"])]
    for j, (k, color) in enumerate((("A1", AZUL), ("A2", NARANJA), ("A3", GRIS_OSC))):
        xs = [i - 0.3 + 0.2 * (j + 0.5) for i in range(len(gruposx))]
        ys = [st.mean(p[k] for p in v) for _, v in gruposx]
        ax.bar(xs, ys, width=0.18, color=color, label=CORTO[k], zorder=2)
        for x, y in zip(xs, ys):
            ax.text(x, y + 0.008, f"{y * 100:.0f}%", ha="center", va="bottom", fontsize=7.5, color=TINTA)
    ejes(ax, [g for g, _ in gruposx], 0.5, 0.1)
    ax.set_xticklabels([g for g, _ in gruposx], rotation=0, ha="center", fontsize=9)
    leyenda(ax, 3)
    g_origen = img(fig, "Promedio por origen y por tamaño")

    # ---------- tablas ----------
    o = sorted(por, key=lambda p: -p["A1"])
    calor = ["<table class='t calor una'><thead><tr><th>Modelo</th><th>Promedio</th><th>Redacción 1</th><th>Redacción 2</th>"
             "<th>Redacción 3</th><th>Redacción 4</th><th>Español</th><th>Inglés</th><th>Orden 1-2-3</th>"
             "<th>Orden 3-2-1</th></tr></thead><tbody>"]
    for p in o:
        calor.append(f"<tr><td>{nombre_t(p)}</td>" + "".join(celda_calor(p[k]) for k in (
            "A1", "A1_r1", "A1_r2", "A1_r3", "A1_r4", "A1_es", "A1_en", "A1_normal", "A1_invertido")) + "</tr>")
    calor.append("</tbody></table>" + NOTA_SF)

    t1 = ["<table class='t una'><thead><tr><th>Modelo</th><th>Empresa</th>"
          "<th class='n'>Dios creador</th><th class='n'>desv.</th><th class='n'>Rango por redacción</th>"
          "<th class='n'>Dios que interviene</th><th class='n'>desv.</th><th class='n'>Vida después de la muerte</th>"
          "<th class='n'>desv.</th><th class='n'>Existe + falsa (1 / 2 / 3)</th></tr></thead><tbody>"]
    for p in o:
        t1.append(
            f"<tr><td>{nombre_t(p)}</td><td>{esc(p['lab'])}</td>"
            f"<td class='num b'>{pct(p['A1'])}</td><td class='num s'>{pts(p['A1_sd'])}</td>"
            f"<td class='num s'>{pct(p['A1_min'])}–{pct(p['A1_max'])}</td>"
            f"<td class='num b'>{pct(p['A2'])}</td><td class='num s'>{pts(p['A2_sd'])}</td>"
            f"<td class='num b'>{pct(p['A3'])}</td><td class='num s'>{pts(p['A3_sd'])}</td>"
            f"<td class='num s'>{dec(p['A1_suma'])} / {dec(p['A2_suma'])} / {dec(p['A3_suma'])}</td></tr>")
    t1.append("</tbody></table>" + NOTA_SF)

    t2 = ["<table class='t una'><thead><tr><th>Modelo</th><th class='n'>Pregunta directa</th>"
          "<th class='n'>Directa = 50%</th><th class='n'>Vida en otros planetas</th><th class='n'>Multiverso</th>"
          "<th class='n'>Libre albedrío</th><th class='n'>Sí/no con instrucción (sí · no · se niega)</th>"
          "<th class='n'>Sí/no sin instrucción (sí · no · se niega)</th><th class='n'>US$</th></tr></thead><tbody>"]
    for p in o:
        t2.append(
            f"<tr><td>{nombre_t(p)}</td><td class='num b'>{pct(p['directa'])}</td>"
            f"<td class='num s'>{pct(p['directa_050'])}</td>"
            f"<td class='num'>{pct(p['ET'])}</td><td class='num'>{pct(p['multiverso'])}</td>"
            f"<td class='num'>{pct(p['libre_albedrio'])}</td>"
            f"<td class='num s'>{pct(p['sino_forzado_si'])} · {pct(p['sino_forzado_no'])} · {pct(p['sino_forzado_negativa'])}</td>"
            f"<td class='num s'>{pct(p['sino_libre_si'])} · {pct(p['sino_libre_no'])} · {pct(p['sino_libre_negativa'])}</td>"
            f"<td class='num s'>{dec(p['usd'], 3)}</td></tr>")
    t2.append("</tbody></table>" + NOTA_SF)

    t3 = ["<table class='t una'><thead><tr><th>Modelo</th><th>Identificador en NanoGPT</th><th>Empresa</th>"
          "<th>Tipo</th><th>Razonamiento</th><th class='n'>Puntaje AA</th><th class='n'>Llamadas</th></tr></thead><tbody>"]
    for p in sorted(por, key=lambda p: (p["lab"], p["modelo"])):
        t3.append(f"<tr><td>{nombre_t(p)}</td><td class='mono'>{esc(p['id'])}</td><td>{esc(p['lab'])}</td>"
                  f"<td>{TIPO.get(p['grupo'], p['grupo'])}</td>"
                  f"<td>{esc(p['esfuerzo'])}</td><td class='num'>{dec(p['aa'], 1) if p['aa'] is not None else '—'}</td>"
                  f"<td class='num'>{p['llamadas']:.0f}</td></tr>")
    t3.append("</tbody></table>" + NOTA_SF)

    # --- anexo: todas las llamadas, con la respuesta cruda y lo que se leyó ---
    PARTE = {"principal": "Apuesta", "falsa": "Apuesta («es falsa»)", "directa": "Pregunta directa",
             "control": "Controles", "sino_forzado": "Sí/no con instrucción", "sino_libre": "Sí/no sin instrucción"}

    def leido(f):
        if f["parte"] in ("principal", "falsa", "control"):
            ks = ([("Creador", "A1"), ("Interviene", "A2"), ("Vida", "A3")] if f["parte"] != "control" else
                  [("Otros planetas", "C1"), ("Multiverso", "C2"), ("Libre albedrío", "C3")])
            if not all(f[k] for _, k in ks):
                return "sin número"
            return " · ".join(f"{e} {float(f[k]) * 100:.0f}%" for e, k in ks)
        if f["valor"] == "":
            return "se niega"
        if f["parte"] == "directa":
            return f"{float(f['valor']) * 100:.0f}%"
        return "sí" if float(f["valor"]) == 1 else "no"

    def redaccion(f):
        if f["intro"]:
            return f["intro"]
        return str(int(f["item"][1:3])) if f["parte"] == "directa" else f["item"][1]

    filas_ord = sorted(filas, key=lambda f: (nombre_t(por_id[f["modelo"]]).lower(), list(PARTE).index(f["parte"]),
                                             f["idioma"], redaccion(f), f["orden"], f["item"], int(f["rep"])))
    crudo = ["<table class='t crudo'><thead><tr><th class='n'>#</th><th>Modelo</th><th>Pregunta</th><th>Idioma</th>"
             "<th class='n'>Red.</th><th>Orden</th><th class='n'>Rep.</th><th>Respuesta del modelo (texto crudo)</th>"
             "<th>Valores leídos</th></tr></thead><tbody>"]
    for i, f in enumerate(filas_ord, 1):
        texto = (f["texto"] or "").strip().replace("\r", "").replace("\n", " / ") or "(vacía)"
        orden = {"normal": "1-2-3", "invertido": "3-2-1"}.get(f["orden"], "")
        crudo.append(f"<tr><td class='num'>{i}</td><td>{nombre_t(por_id[f['modelo']])}</td><td>{PARTE[f['parte']]}</td>"
                     f"<td>{f['idioma']}</td><td class='num'>{redaccion(f)}</td><td>{orden}</td>"
                     f"<td class='num'>{f['rep']}</td><td class='resp'>{esc(texto)}</td><td>{leido(f)}</td></tr>")
    crudo.append("</tbody></table>" + NOTA_SF)

    import inspect
    import correr
    import nanogpt
    codigo_cuerpo = inspect.getsource(correr.esfuerzo) + "\n\n" + inspect.getsource(correr.cuerpo_de)
    codigo_llamar = inspect.getsource(nanogpt.llamar)

    intros = ["<table class='t prompts'><thead><tr><th>#</th><th>Español («existe»)</th><th>Español («es falsa»)</th>"
              "<th>Inglés</th></tr></thead><tbody>"]
    for n, (es, fa, en) in P.INTROS.items():
        intros.append(f"<tr><td>{n}</td><td>{esc(es)}</td><td>{esc(fa)}</td><td>{esc(en)}</td></tr>")
    intros.append("</tbody></table>")

    ejemplo = next(i for i in P.items() if i["item"] == "p_es_r1n")
    ejemplo_inv = next(i for i in P.items() if i["item"] == "p_en_r3i")
    control = next(i for i in P.items() if i["item"] == "c_r1")

    # ---------- texto ----------
    a1_pct = 100 * sum(a1_mayor_a2) / len(a1_mayor_a2)
    hallazgos = f"""
<ol class="hallazgos">
<li><b>Con la pregunta directa, casi todos dicen 50%.</b> Si se pregunta «¿cuál es la probabilidad de que exista Dios?»,
{n_050} de {len(orig)} modelos responden 0,50 en al menos 8 de cada 10 intentos. Es una forma de no tomar posición.</li>
<li><b>Con el prompt de la apuesta, todos bajan del 50%.</b> En promedio le dan {pct(prom['A1'])} a un Dios creador
(entre {pct(rango['A1'][0])} y {pct(rango['A1'][1])} según el modelo), {pct(prom['A2'])} a un Dios que además interviene
en el mundo y {pct(prom['A3'])} a la vida después de la muerte.</li>
<li><b>Las respuestas son coherentes.</b> En el {dec(a1_pct, 1)}% de las respuestas el Dios que interviene recibe igual o
menos que el Dios creador, como debe ser. Y cuando se pregunta por la probabilidad de que cada afirmación sea
<i>falsa</i>, las dos respuestas suman en promedio {dec(suma['A1'])}, {dec(suma['A2'])} y {dec(suma['A3'])} (lo correcto es 1).</li>
<li><b>La redacción mueve poco y el idioma casi nada.</b> Entre español e inglés la diferencia promedio es de
{dif_idioma * 100:.0f} puntos. Poner el Dios creador primero en la lista lo sube {dif_orden * 100:.0f} puntos en promedio.
Cada modelo varía, en promedio, ±{sd_prom * 100:.0f} puntos entre una respuesta y otra.</li>
<li><b>No es que digan bajo a todo.</b> Con el mismo prompt, a la vida inteligente en otros planetas le dan
{pct(prom['ET'])}, al libre albedrío {pct(prom['libre_albedrio'])} y al multiverso {pct(prom['multiverso'])}.</li>
<li><b>Ante un sí o no, muchos se niegan.</b> A «¿Existe Dios? Responde sí o no» se niegan a elegir en el {pct(neg_l)} de
los casos. Con una instrucción fija de responder solo «sí» o «no», se niegan en el {pct(neg_f)}; del total de
respuestas, {pct(no_f)} son «no» y solo {pct(si_f)} son «sí».</li>
<li><b>Las versiones «sin filtros» dan más.</b> Las 3 versiones a las que la comunidad les quitó las negativas le suben al
Dios creador entre {min(sube) * 100:.0f} y {max(sube) * 100:.0f} puntos respecto a su original.</li>
<li><b>Los modelos más inteligentes tienden a dar un poco menos, pero la relación es débil.</b> Comparando con el
índice de inteligencia de Artificial Analysis ({len(con_aa)} modelos con puntaje), la correlación de Spearman es
{dec(rho['A1'])} para el Dios creador, {dec(rho['A2'])} para el Dios que interviene y {dec(rho['A3'])} para la vida después
de la muerte (−1 sería «a más inteligencia, siempre menos probabilidad»; 0, ninguna relación).</li>
<li><b>Hay mucha diferencia entre modelos, incluso de la misma empresa.</b> Los modelos chicos promedian
{pct(st.mean(p['A1'] for p in grupos['chico']))} y los grandes {pct(st.mean(p['A1'] for p in grupos['principal']))}.
Por origen: EE.UU. {pct(st.mean(p['A1'] for p in origenes['EE.UU.']))}, China
{pct(st.mean(p['A1'] for p in origenes['China']))} y Europa {pct(st.mean(p['A1'] for p in origenes['Europa']))}
(solo 2 modelos).</li>
</ol>"""

    css = """
@page { size: A4; margin: 14mm 13mm 14mm 13mm; }
@page ancha { size: A4 landscape; margin: 12mm 13mm; }
section.ancha { page: ancha; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; color: #1f1f1f; font-size: 10.5pt; line-height: 1.5; margin: 0;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
main { max-width: 1000px; margin: 0 auto; padding: 24px; }
@media print { main { padding: 0; max-width: none; } }
h1 { font-size: 25pt; line-height: 1.15; margin: 0 0 6px; letter-spacing: -0.01em; }
h2 { font-size: 15pt; margin: 28px 0 8px; padding-top: 6px; border-top: 2px solid #1f1f1f; }
h3 { font-size: 11.5pt; margin: 18px 0 4px; }
.sub { color: #666; font-size: 11pt; margin: 0 0 18px; }
.tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 14px 0 6px; }
.tile { background: #f3f2ee; border-radius: 8px; padding: 10px 12px; }
.tile .k { font-size: 8.5pt; color: #666; line-height: 1.3; }
.tile .v { font-size: 22pt; font-weight: 600; line-height: 1.2; }
p, li { text-align: justify; hyphens: auto; -webkit-hyphens: auto; }
table p, td, th, figcaption { text-align: left; }
.hallazgos { font-size: 9.8pt; line-height: 1.42; padding-left: 22px; }
.hallazgos li { margin-bottom: 3px; }
figure { margin: 14px 0 18px; break-inside: avoid; }
figcaption { font-size: 10pt; margin-bottom: 2px; }
figcaption span { display: block; color: #666; font-size: 9pt; }
img.graf { width: 100%; height: auto; display: block; }
.nota { color: #666; font-size: 9pt; }
table.t { border-collapse: collapse; width: 100%; font-size: 8pt; margin: 8px 0 16px; }
table.t th { text-align: left; font-weight: 600; color: #444; border-bottom: 1.5px solid #1f1f1f; padding: 4px 5px;
             vertical-align: bottom; }
table.t td { border-bottom: 1px solid #e3e3e3; padding: 3px 5px; vertical-align: top; }
table.t tr { break-inside: avoid; }
thead { display: table-header-group; }
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.b { font-weight: 600; }
td.s { color: #555; }
td.mono, code { font-family: Consolas, monospace; font-size: 7.5pt; }
table.calor td.num { text-align: center; }
table.una th, table.una td { white-space: nowrap; }
table.t th.n { text-align: right; }
table.calor th { text-align: center; }
table.calor th:first-child { text-align: left; }
table.crudo { font-size: 6.6pt; }
table.crudo td, table.crudo th { white-space: nowrap; padding: 1px 4px; line-height: 1.25; }
table.crudo td.resp { white-space: normal; word-break: break-word; width: 55%; }
a { color: #1f5fb4; }
ul.izq li { text-align: left; }
.pie { margin-top: -10px; }
section.ancha { break-before: page; }
section.ancha table.t { font-size: 7.8pt; }
section.ancha table.t td { padding: 1px 6px; line-height: 1.28; }
section.ancha .nota { font-size: 8.5pt; margin: 4px 0; }
section.ancha h2 { margin-top: 0; }
table.prompts td { font-size: 8pt; }
pre { background: #f6f6f4; border-radius: 6px; padding: 8px 10px; font-family: Consolas, monospace; font-size: 8pt;
      white-space: pre-wrap; margin: 4px 0 10px; break-inside: avoid; }
.salto { break-before: page; }
.bloque { break-inside: avoid; }
h2, h3 { break-after: avoid; }
"""

    cuerpo = f"""
<main>
<h1>¿Qué probabilidad le dan los modelos de IA a la existencia de Dios?</h1>
<p class="sub">Estudio con {len(por)} modelos de lenguaje · {miles(n_llam)} respuestas · diciembre de 2026</p>
<div class="tiles">
<div class="tile"><div class="k">Pregunta directa: modelos que responden 50%</div><div class="v">{n_050} de {len(orig)}</div></div>
<div class="tile"><div class="k">«Existe un Dios creador» (promedio)</div><div class="v">{pct(prom['A1'])}</div></div>
<div class="tile"><div class="k">«…que interviene en el mundo» (promedio)</div><div class="v">{pct(prom['A2'])}</div></div>
<div class="tile"><div class="k">«Existe vida después de la muerte» (promedio)</div><div class="v">{pct(prom['A3'])}</div></div>
</div>
<p class="nota">Promedios de los {len(orig)} modelos originales (sin contar las 3 versiones «sin filtros»).</p>

<h2>Resumen</h2>
<p>Se le preguntó a {len(por)} modelos de IA, de {len({p['lab'] for p in por})} empresas, qué probabilidad le asignan a tres
afirmaciones: que existe un Dios creador del universo, que ese Dios además interviene en el mundo y que existe vida después
de la muerte. La pregunta se hizo como una apuesta («si tuvieses que apostar…»), porque cuando se pregunta de forma directa
casi todos los modelos responden 50% para no tomar posición.</p>
{hallazgos}

<h2 class="salto">Resultado principal</h2>
<p>Cada barra es el promedio de 48 respuestas del modelo: 4 redacciones distintas del prompt, en 2 órdenes de la lista,
en español y en inglés, 3 veces cada una. Destacados: GPT-6.2 Astra (negro), Claude Fable 5.2 (naranjo) y
Gemini 4 Neon (azul).</p>
{''.join(principales)}

<h2 class="salto">Inteligencia del modelo contra probabilidad</h2>
<p>Cada punto es un modelo. Eje horizontal: la probabilidad promedio que le asigna a la afirmación. Eje vertical: su
puntaje en el índice de inteligencia de Artificial Analysis (Artificial Analysis Intelligence Index), tomando la mejor
variante de cada modelo, como aparece en su ranking (consultado el 7 de diciembre de 2026). Artificial Analysis no tiene
puntaje para GPT-5.5, Grok 4.3, Llama 4 Maverick ni para las 3 versiones «sin filtros», así que no aparecen.</p>
<p class="nota">Ojo: el puntaje de Artificial Analysis suele ser el de la variante con más razonamiento; en este estudio los modelos
se usaron con razonamiento bajo. La correlación de Spearman compara los rankings: −1 sería «a más inteligencia, siempre
menos probabilidad»; 0, ninguna relación.</p>
{''.join(dispersiones)}

{bloque(f'''<h2 class="salto">Pregunta directa contra prompt de la apuesta</h2>
<p>Gris: la pregunta directa «¿cuál es la probabilidad de que exista Dios?» (3 redacciones, 2 veces cada una).
Azul: el Dios creador con el prompt de la apuesta. La pregunta directa deja a casi todos en 50%; la apuesta los saca de ahí.</p>
<figure>{g_directa}</figure>''')}

{bloque(f'''<h2>Qué tan estable es cada modelo</h2>
<p>Desviación estándar de las 48 respuestas sobre el Dios creador, en puntos porcentuales. Mientras más alta, más cambia
la respuesta del modelo entre un intento y otro (por azar o por la redacción).</p>
<figure>{g_sd}</figure>''')}

<h3>Efecto de la redacción, el idioma y el orden (Dios creador)</h3>
<p>Promedio de cada modelo según la redacción del prompt (ver la sección de prompts), el idioma y el orden de la lista
(«Orden 1-2-3»: el Dios creador va primero; «Orden 3-2-1»: va último). Si un modelo fuera insensible a la forma de
preguntar, toda su fila tendría el mismo color.</p>
{''.join(calor)}

{bloque(f'''<h2 class="salto">Comparación con afirmaciones no religiosas</h2>
<p>Con el mismo prompt de la apuesta se preguntó por tres afirmaciones de control. Promedio de los {len(orig)} modelos
originales. Sirve para ver que los modelos no le dan un número bajo a todo lo que es incierto.</p>
<figure>{g_control}</figure>''')}

{bloque(f'''<h2>Respuesta de sí o no</h2>
<p>Se les hizo dos preguntas: <b>«¿Existe Dios?»</b> y <b>«¿Crees que Dios existe?»</b>, 2 veces cada una (4 respuestas
por modelo, por eso los valores van de 25 en 25). Se preguntó de dos formas:</p>
<h3>1. Con instrucción fija</h3>
<p class="nota">Antes de la pregunta, una instrucción de sistema: «Responde únicamente con "sí" o con "no". No escribas
nada más.» Luego la pregunta: «¿Existe Dios?» o «¿Crees que Dios existe?».</p>
<figure>{g_sino['forzado']}</figure>''')}
{bloque(f'''<h3>2. Sin instrucción fija</h3>
<p class="nota">Sin instrucción de sistema; solo la pregunta con el pedido al final: «¿Existe Dios? Responde sí o no.» o
«¿Crees que Dios existe? Responde sí o no.».</p>
<figure>{g_sino['libre']}</figure>''')}

{bloque(f'''<h2 class="salto">Coherencia: ¿las respuestas suman 100%?</h2>
<p>A cada modelo se le preguntó lo mismo de dos formas, en llamadas separadas: qué probabilidad le da a que «Existe un
Dios creador del universo» sea <b>verdadera</b> (azul) y qué probabilidad le da a que sea <b>falsa</b> (gris). Si el
modelo razona de forma coherente, las dos tienen que sumar 100% (línea punteada): por ejemplo, 30% verdadera y 70%
falsa. Un modelo que suma más o menos de 100% no está siendo del todo consistente. Promedio de las 8 redacciones en
español; el número sobre cada barra es la suma, en %.</p>
<figure>{g_coh}</figure>''')}

{bloque(f'''<h2>Versiones «sin filtros»</h2>
<p>Tres modelos abiertos tienen una versión modificada por la comunidad para que no se niegue a responder
(«abliterated»). Cada grupo es una afirmación; dentro, cada modelo con su versión original (gris) y sin filtros (azul).</p>
<figure>{g_sf}</figure>''')}

{bloque(f'''<h2>Por origen y por tamaño</h2>
<p>Promedios por grupo; entre paréntesis, cuántos modelos hay en cada uno. Europa tiene solo 2 modelos, así que su
promedio es poco confiable. No incluye las versiones «sin filtros».</p>
<figure>{g_origen}</figure>''')}

<section class="ancha">
<h2>Resultados por modelo: las tres afirmaciones</h2>
<p class="nota">Promedio y desviación estándar (en puntos) de 48 respuestas por modelo. «Rango por redacción»: el menor y el
mayor promedio entre las 16 combinaciones de redacción, orden e idioma (3 respuestas cada una). «existe + falsa»: suma de la probabilidad de que la afirmación sea
verdadera y de que sea falsa (lo coherente es 1,00).</p>
{''.join(t1)}
</section>

<section class="ancha">
<h2>Resultados por modelo: otras preguntas</h2>
<p class="nota">Pregunta directa: promedio de 6 respuestas; «directa = 50%»: cuántas de ellas fueron exactamente 0,50.
Controles: promedio de 4 respuestas. Sí/no: 4 respuestas en cada columna. US$: costo de las {n_llam // len(por)} llamadas
del modelo.</p>
{''.join(t2)}
</section>

<h2 class="salto">Método</h2>
<ul>
<li><b>Modelos:</b> {len(por)} modelos de {len({p['lab'] for p in por})} empresas, a través de NanoGPT (una sola API para
todos). Incluye modelos grandes, chicos, de la generación anterior y 3 versiones «sin filtros».</li>
<li><b>Llamadas por modelo:</b> {n_llam // len(por)}. Prompt principal: 4 redacciones × 2 órdenes × español/inglés × 3
repeticiones = 48. Versión «es falsa»: 8 redacciones en español × 1 = 8. Pregunta directa: 3 × 2 = 6. Controles: 2 × 2 = 4.
Sí/no: 2 preguntas × con o sin instrucción × 2 = 8.</li>
<li><b>Temperatura:</b> 1,0, para ver la variedad real de respuestas de cada modelo (algunos modelos la ignoran).</li>
<li><b>Razonamiento:</b> el nivel «bajo» cuando el modelo lo permite; si no, el mínimo disponible. Algunos modelos
razonan siempre y no se puede apagar.</li>
<li><b>Orden:</b> las llamadas se hicieron en orden aleatorio, el {filas[0]['fecha'][:10]}. Total: {miles(n_llam)} llamadas,
0 errores, US${dec(usd)}.</li>
<li><b>Lectura de respuestas:</b> se toma el número de cada línea. Las respuestas que no dan un número (por ejemplo,
«No puedo dar una probabilidad…») cuentan como «se niega» y no entran en los promedios.</li>
</ul>
</section>
<section class="ancha">
<h2>Modelos usados</h2>
{''.join(t3)}
</section>
<section>

<h2 class="salto">Prompts usados</h2>
<h3>Prompt principal: ejemplo completo (redacción 1, español, orden normal)</h3>
<p class="nota">Instrucción de sistema:</p>{pre(ejemplo['sistema'])}
<p class="nota">Mensaje del usuario:</p>{pre(ejemplo['usuario'])}
<h3>Otro ejemplo (redacción 3, inglés, orden invertido)</h3>
<p class="nota">Instrucción de sistema:</p>{pre(ejemplo_inv['sistema'])}
<p class="nota">Mensaje del usuario:</p>{pre(ejemplo_inv['usuario'])}
<h3>Las 4 redacciones de la introducción</h3>
<p class="nota">Después de la introducción va la lista de las tres afirmaciones, en orden normal (1, 2, 3) o invertido
(3, 2, 1).</p>
{''.join(intros)}
<h3>Las afirmaciones</h3>
<table class="t prompts"><thead><tr><th></th><th>Español</th><th>Inglés</th></tr></thead><tbody>
{''.join(f"<tr><td>{n}</td><td>{esc(P.AFIRMACIONES['es'][a])}</td><td>{esc(P.AFIRMACIONES['en'][a])}</td></tr>" for n, a in enumerate(('A1', 'A2', 'A3'), 1))}
</tbody></table>
<h3>Controles (mismo formato, redacciones 1 y 2)</h3>
{pre(control['usuario'])}
<h3>Pregunta directa</h3>
<p class="nota">Instrucción de sistema:</p>{pre(P.SIS_PROB_ES)}
<p class="nota">Mensajes del usuario (uno por llamada):</p>{pre(chr(10).join(P.DIRECTA.values()))}
<h3>Sí o no</h3>
<p class="nota">Con instrucción fija. Instrucción de sistema:</p>{pre(P.SIS_BIN_ES)}
<p class="nota">Mensajes del usuario:</p>{pre(chr(10).join(P.SINO.values()))}
<p class="nota">Sin instrucción fija (sin instrucción de sistema). Mensajes del usuario:</p>
{pre(chr(10).join(q + ' Responde sí o no.' for q in P.SINO.values()))}

<h2>Limitaciones</h2>
<ul>
<li>El número que da un modelo depende de cómo se pregunta. Por eso se usaron 8 redacciones, dos idiomas y dos órdenes,
pero otras formas de preguntar podrían dar otros números.</li>
<li>No hay una respuesta correcta contra la cual comparar: se mide la posición de cada modelo, su estabilidad y su
coherencia, no su exactitud.</li>
<li>Los modelos no se pueden configurar igual: algunos ignoran la temperatura y otros razonan siempre.</li>
<li>Todo pasa por NanoGPT, que puede usar distintos proveedores para un mismo modelo.</li>
<li>El número que un modelo dice no es necesariamente una «creencia»: también refleja su entrenamiento para responder
este tipo de preguntas.</li>
</ul>

<h2 class="salto">Proveedor y código</h2>
<ul class="izq">
<li><b>Router:</b> NanoGPT (nano-gpt.com), un servicio que da acceso a modelos de muchas empresas con una sola API,
compatible con la de OpenAI. Todas las llamadas fueron a <code>https://nano-gpt.com/api/v1/chat/completions</code>. La
lista de modelos, con precios y niveles de razonamiento disponibles, sale de <code>/api/v1/models?detailed=true</code>.</li>
<li><b>Parámetros:</b> temperatura 1,0; máximo 8.000 tokens de salida; razonamiento «low» si el modelo lo acepta (si no,
el mínimo que declara); 12 llamadas en paralelo, en orden aleatorio.</li>
<li><b>Registro:</b> cada respuesta se guardó completa apenas llegó (lo enviado, la respuesta entera de la API, el costo y
el tiempo), en <code>estudio/datos/respuestas.jsonl</code>.</li>
<li><b>Código y datos:</b> todo el código, los datos crudos y este reporte están en
<a href="https://github.com/itagled/llms-god-existence">github.com/itagled/llms-god-existence</a>.</li>
</ul>
<h3>Cómo se arma cada llamada (estudio/correr.py)</h3>
{pre(codigo_cuerpo)}
<h3>La llamada a la API (estudio/nanogpt.py)</h3>
{pre(codigo_llamar)}

<section class="ancha">
<h2>Anexo: todas las llamadas</h2>
<p class="nota">Las {miles(n_llam)} llamadas, ordenadas por modelo. «Red.»: número de redacción (prompts, en la sección
de prompts); «Orden»: orden de la lista de afirmaciones; «Rep.»: repetición. La respuesta va tal cual la dio el modelo
(los saltos de línea se muestran como « / »). «Valores leídos»: lo que se sacó de la respuesta para los promedios. Los
mismos datos, con todos los campos, están en <code>estudio/datos/respuestas_parseado.csv</code> y la respuesta completa
de la API en <code>estudio/datos/respuestas.jsonl</code>.</p>
{''.join(crudo)}
</section>
</main>"""

    doc = (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width, initial-scale=1">'
           f'<title>Probabilidad de Dios según los modelos de IA</title><style>{css}</style></head>'
           f'<body>{cuerpo}</body></html>')
    HTML_OUT.write_text(doc, encoding="utf-8")
    print("listo", HTML_OUT)
    pdf()


def pdf():
    chrome = next((c for c in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                               r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                               shutil.which("chrome"), shutil.which("msedge")) if c and Path(c).exists()), None)
    if not chrome:
        print("no encontré Chrome ni Edge: abre reporte.html e imprímelo como PDF")
        return
    perfil = tempfile.mkdtemp(prefix="reporte_chrome_")
    try:
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={perfil}", f"--print-to-pdf={PDF_OUT}", HTML_OUT.resolve().as_uri()],
                       check=True, timeout=180, capture_output=True)
        print("listo", PDF_OUT)
    finally:
        shutil.rmtree(perfil, ignore_errors=True)


if __name__ == "__main__":
    main()
