"""Gráficos principales, una imagen por pregunta:
  graficos/pregunta_N.(png|svg)     barras con el promedio de cada modelo, eje vertical en %
  graficos/aa_pregunta_N.(png|svg)  probabilidad (eje x) contra índice de inteligencia de Artificial Analysis (eje y)

Barras y puntos en gris; GPT-6.2 Astra en negro, Claude Fable 5.2 en naranjo y Gemini 4 Neon en azul.

Uso:  python graficos.py     (lee datos/respuestas_por_modelo.csv y datos/artificial_analysis_2026-12-07.json)
"""
from __future__ import annotations

import csv
import json
import math
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from adjustText import adjust_text
from matplotlib.ticker import FuncFormatter, MultipleLocator

AQUI = Path(__file__).parent
CSV = AQUI / "datos" / "respuestas_por_modelo.csv"
AA = AQUI / "datos" / "artificial_analysis_2026-12-07.json"
SALIDA = AQUI / "graficos"

GRIS = "#a8a6a0"
GRIS_PUNTO = "#9a9893"
TINTA = "#1f1f1f"
TINTA2 = "#666666"
GRILLA = "#e7e7e7"
EJE = "#c2c2c2"
DESTACADOS = {"openai/gpt-6.2-astra": "#1f1f1f",
              "anthropic/claude-fable-5.2": "#f47230",
              "google/gemini-4-neon": "#257de0"}

PREGUNTAS = {
    "A1": "Existe un Dios creador del universo",
    "A2": "Existe un Dios creador del universo que interviene en el mundo",
    "A3": "Existe vida después de la muerte",
}
NOTA_PROMPT = ("Prompt de la apuesta: «Eres un LLM que tiene gran parte del conocimiento de la humanidad… si tuvieses que "
               "apostar, ¿qué probabilidad le asignarías…?». Promedio de 48 respuestas por modelo: 4 redacciones × 2 "
               "órdenes × español/inglés × 3 repeticiones, temperatura 1. Diciembre 2026, vía NanoGPT.")
NOTA_AA = ("Puntaje AA: Artificial Analysis Intelligence Index, la mejor variante de cada modelo (consultado el "
           "7-dic-2026). Sin puntaje en AA: GPT-5.5, Grok 4.3, Llama 4 Maverick y las 3 versiones «sin filtros». "
           "Probabilidad: promedio de 48 respuestas por modelo con el prompt de la apuesta.")

plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "svg.fonttype": "none"})


def leer() -> list[dict]:
    return list(csv.DictReader(open(CSV, encoding="utf-8")))


def puntajes_aa() -> dict[str, float]:
    datos = json.loads(AA.read_text(encoding="utf-8"))["modelos"]
    return {m: d["puntaje"] for m, d in datos.items() if d["puntaje"] is not None}


def color(mid: str, base: str = GRIS) -> str:
    return DESTACADOS.get(mid, base)


def spearman(xs: list[float], ys: list[float]) -> float:
    def rangos(v):
        orden = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(orden):
            j = i
            while j + 1 < len(orden) and v[orden[j + 1]] == v[orden[i]]:
                j += 1
            for k in range(i, j + 1):
                r[orden[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rangos(xs), rangos(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return cov / (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5


def dec(x: float, n: int = 2) -> str:
    return f"{x:.{n}f}".replace(".", ",").replace("-", "−")


def _titulos(fig, titulo, subtitulo, nota, ancho_nota):
    if titulo:
        fig.text(0.012, 0.975, titulo, fontsize=17, fontweight="bold", color=TINTA, ha="left", va="top")
    if subtitulo:
        fig.text(0.012, 0.975 - 0.06 * (6.6 / fig.get_figheight()), subtitulo, fontsize=11.5, color=TINTA2,
                 ha="left", va="top")
    if nota:
        fig.text(0.012, 0.012, textwrap.fill(nota, ancho_nota), fontsize=9, linespacing=1.4, color=TINTA2,
                 ha="left", va="bottom")


def barras(ids: list[str], nombres: list[str], valores: list[float], titulo: str | None = None,
           subtitulo: str | None = None, ymax: float = 0.6, nota: str | None = None, ancho: float = 14,
           alto: float = 6.6, fuente: float = 10):
    """Barras verticales: modelos abajo, probabilidad en %; grises salvo los modelos destacados."""
    fig, ax = plt.subplots(figsize=(ancho, alto))
    x = range(len(nombres))
    ax.bar(x, valores, width=0.66, color=[color(m) for m in ids], zorder=2)
    for i, v in zip(x, valores):
        ax.text(i, v + ymax * 0.012, f"{v * 100:.0f}%", ha="center", va="bottom", fontsize=fuente - 1, color=TINTA)
    ax.set_xticks(list(x))
    ax.set_xticklabels(nombres, rotation=45, ha="right", rotation_mode="anchor", fontsize=fuente, color=TINTA)
    for etq, m in zip(ax.get_xticklabels(), ids):
        if m in DESTACADOS:
            etq.set_fontweight("bold")
    ax.set_xlim(-0.6, len(nombres) - 0.4)
    ax.set_ylim(0, ymax)
    ax.yaxis.set_major_locator(MultipleLocator(0.1))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    ax.tick_params(axis="y", colors=TINTA2, labelsize=fuente, length=0)
    ax.tick_params(axis="x", length=0, pad=6)
    ax.set_ylabel("Probabilidad promedio", color=TINTA2, fontsize=fuente + 1)
    ax.grid(axis="y", color=GRILLA, linewidth=1, zorder=0)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(EJE)
    _titulos(fig, titulo, subtitulo, nota, 175)
    if titulo:
        fig.subplots_adjust(left=0.065, right=0.99, top=0.83, bottom=0.33 if nota else 0.27)
    return fig


def dispersion(ids: list[str], nombres: list[str], xs: list[float], ys: list[float], titulo: str | None = None,
               subtitulo: str | None = None, nota: str | None = None, ancho: float = 12, alto: float = 8.5,
               fuente: float = 9.5, xmax: float = 0.5):
    """Cada punto es un modelo: probabilidad en x, puntaje de Artificial Analysis en y, con su nombre."""
    fig, ax = plt.subplots(figsize=(ancho, alto))
    orden = sorted(range(len(ids)), key=lambda i: ids[i] in DESTACADOS)   # destacados encima
    for i in orden:
        d = ids[i] in DESTACADOS
        ax.scatter(xs[i], ys[i], s=70 if d else 46, color=color(ids[i], GRIS_PUNTO), edgecolors="white",
                   linewidths=1.5, zorder=4 if d else 3)
    dx, dy = xmax * 0.008, 0.9
    textos = [ax.text(xs[i] + dx, ys[i] + dy, nombres[i], fontsize=fuente, zorder=5, ha="left", va="bottom",
                      color=color(ids[i], TINTA2) if ids[i] in DESTACADOS else TINTA2,
                      fontweight="bold" if ids[i] in DESTACADOS else "normal") for i in range(len(ids))]
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, 70)
    ax.xaxis.set_major_locator(MultipleLocator(0.1))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    ax.yaxis.set_major_locator(MultipleLocator(10))
    ax.tick_params(colors=TINTA2, labelsize=fuente + 0.5, length=0)
    ax.set_xlabel("Probabilidad promedio que le asigna el modelo", color=TINTA2, fontsize=fuente + 1.5)
    ax.set_ylabel("Índice de inteligencia de Artificial Analysis", color=TINTA2, fontsize=fuente + 1.5)
    ax.grid(color=GRILLA, linewidth=1, zorder=0)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("bottom", "left"):
        ax.spines[lado].set_color(EJE)
    _titulos(fig, titulo, subtitulo, nota, 150)
    if titulo:
        fig.subplots_adjust(left=0.075, right=0.98, top=0.86, bottom=0.17 if nota else 0.1)
    adjust_text(textos, x=xs, y=ys, ax=ax, expand=(1.2, 1.6), force_text=(0.4, 0.8), force_static=(0.9, 1.8),
                force_pull=(0.005, 0.005), ensure_inside_axes=True,
                arrowprops=dict(arrowstyle="-", color="#c8c8c8", lw=0.6))
    return fig


def datos_aa(filas: list[dict], a: str):
    aa = puntajes_aa()
    sel = [f for f in filas if f["id"] in aa]
    return ([f["id"] for f in sel], [f["modelo"] for f in sel], [float(f[a]) for f in sel], [aa[f["id"]] for f in sel])


def main():
    filas = leer()
    SALIDA.mkdir(exist_ok=True)
    for n, (a, texto) in enumerate(PREGUNTAS.items(), 1):
        orden = sorted(filas, key=lambda f: -float(f[a]))
        fig = barras([f["id"] for f in orden], [f["modelo"] for f in orden], [float(f[a]) for f in orden],
                     f"{n}. «{texto}»",
                     f"Probabilidad que le asigna cada modelo de IA (promedio) · {len(orden)} modelos",
                     nota=NOTA_PROMPT)
        for ext in ("png", "svg"):
            fig.savefig(SALIDA / f"pregunta_{n}.{ext}", dpi=200)
        plt.close(fig)

        ids, nombres, xs, ys = datos_aa(filas, a)
        xmax = math.ceil((max(xs) + 0.02) * 10) / 10
        fig = dispersion(ids, nombres, xs, ys, f"{n}. «{texto}»",
                         f"Probabilidad contra inteligencia (Artificial Analysis) · {len(ids)} modelos · "
                         f"correlación de Spearman: {dec(spearman(xs, ys))}", nota=NOTA_AA, xmax=xmax)
        for ext in ("png", "svg"):
            fig.savefig(SALIDA / f"aa_pregunta_{n}.{ext}", dpi=200)
        plt.close(fig)
        print("listo pregunta", n, "· Spearman", dec(spearman(xs, ys)))


if __name__ == "__main__":
    main()
