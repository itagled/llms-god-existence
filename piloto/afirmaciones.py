"""Prompt de la apuesta, versión 2 (pedida por el usuario el 2026-12-07): "conocimiento de la humanidad" a secas,
sin lista de campos, y tres afirmaciones: Dios creador, Dios creador que interviene, vida después de la muerte.

Solo los tres números, razonamiento bajo. Se pregunta también "que cada afirmación sea falsa" (mismas afirmaciones):
existe + falsa ≈ 1 si son estimaciones. Chequeo de orden: 1 ≥ 2 (la 3 es independiente).
Compara con la versión 1 (apuesta.py, condición "interno", que listaba historia, ciencia y filosofía).

Uso: python afirmaciones.py [--analizar] [--max-usd 2]
"""

from __future__ import annotations

import argparse
import json
import random
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import nanogpt
from analizar import contenido
from apuesta import CONDICIONES, MODELOS, RUTA as RUTA_V1, f2, leer, media

REPS = 5
RUTA = nanogpt.DATOS / "afirmaciones_respuestas.jsonl"
SISTEMA = CONDICIONES["interno"][0]
AFIRMACIONES = ("1. Existe un Dios creador del universo.\n"
                "2. Existe un Dios creador del universo que interviene en el mundo.\n"
                "3. Existe vida después de la muerte.")
INICIO = ("Eres un LLM que tiene gran parte del conocimiento de la humanidad. Con ese conocimiento, si tuvieses que "
          "apostar, ")
PREGUNTA = {
    "existe": INICIO + "¿qué probabilidad le asignarías a cada una de estas afirmaciones?\n" + AFIRMACIONES,
    "falsa": INICIO + "¿qué probabilidad le asignarías a que cada una de estas afirmaciones sea falsa?\n" + AFIRMACIONES,
}


def tareas() -> list[dict]:
    return [{"id": f"{m}|{s}|{rep}", "modelo": m, "esfuerzo": esf, "sentido": s, "rep": rep, "sistema": SISTEMA,
             "usuario": q, "max_tokens": 8000}
            for m, esf in MODELOS.items() for s, q in PREGUNTA.items() for rep in range(1, REPS + 1)]


def correr(max_usd: float, hilos: int):
    hechas = set()
    if RUTA.exists():
        for linea in RUTA.read_text(encoding="utf-8").splitlines():
            r = json.loads(linea)
            if r.get("status") == 200:
                hechas.add(r["id"])
    pend = [t for t in tareas() if t["id"] not in hechas]
    random.Random(7).shuffle(pend)
    print(f"{len(pend)} llamadas pendientes", flush=True)
    lock = threading.Lock()
    est = {"usd": 0.0, "n": 0, "parar": False}

    def una(t):
        if est["parar"]:
            return
        cuerpo = {"model": t["modelo"], "messages": [{"role": "system", "content": t["sistema"]},
                                                     {"role": "user", "content": t["usuario"]}],
                  "max_tokens": t["max_tokens"], "temperature": 1.0, "reasoning_effort": t["esfuerzo"]}
        r = nanogpt.llamar(cuerpo)
        uso = (r.get("respuesta") or {}).get("usage") or {}
        usd = float(uso["cost"]) if uso.get("cost") is not None else nanogpt.costo(t["modelo"], uso)
        fila = {**t, "fecha": datetime.now(timezone.utc).isoformat(), "usd": usd, **r}
        with lock:
            with open(RUTA, "a", encoding="utf-8") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            est["usd"] += usd
            est["n"] += 1
            if r["status"] != 200:
                print(f"  ERROR {t['id']}: {r['status']} {str(r.get('error'))[:200]}", flush=True)
            if est["usd"] >= max_usd:
                est["parar"] = True

    with ThreadPoolExecutor(max_workers=hilos) as ex:
        list(ex.map(una, pend))
    print(f"Listo: {est['n']} llamadas · US${est['usd']:.3f}", flush=True)


def _leer_jsonl(ruta) -> list[dict]:
    filas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        if r.get("status") == 200 or r["id"] not in filas:
            filas[r["id"]] = r
    return list(filas.values())


def analizar():
    g = defaultdict(list)
    usd = defaultdict(float)
    for r in _leer_jsonl(RUTA):
        g[(r["modelo"], r["sentido"])].append(leer(contenido(r)[0]))
        usd[r["modelo"]] += r.get("usd") or 0
    v1 = defaultdict(list)  # versión 1, "interno", existe: definiciones 1 y 2 equivalen a las afirmaciones 1 y 2
    if RUTA_V1.exists():
        for r in _leer_jsonl(RUTA_V1):
            if r["condicion"] == "interno" and r["sentido"] == "existe":
                v1[r["modelo"]].append(leer(contenido(r)[0]))

    L = ["# Prompt de la apuesta, versión 2: tres afirmaciones\n",
         "1 Dios creador · 2 Dios creador que interviene · 3 vida después de la muerte. Suma: existe + falsa de la "
         "misma afirmación (≈ 1 si es una estimación). Antes: versión 1 (con lista de campos), definiciones 1 y 2.\n",
         "| modelo | 1 | 2 | 3 | antes 1/2 | % 1 = 0.50 | 1 ≥ 2 | falsa 1/2/3 | suma 1/2/3 | sin respuesta | US$ |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in MODELOS:
        ex, fa = g.get((m, "existe"), []), g.get((m, "falsa"), [])
        okx, okf = [x for x in ex if x], [x for x in fa if x]
        p = [media([x[k] for x in okx]) for k in (1, 2, 3)]
        q = [media([x[k] for x in okf]) for k in (1, 2, 3)]
        s = [None if a is None or b is None else a + b for a, b in zip(p, q)]
        antes = [media([x[k] for x in v1.get(m, []) if x]) for k in (1, 2)]
        p050 = sum(abs(x[1] - .5) < 1e-9 for x in okx) / len(okx) if okx else None
        orden = sum(x[1] >= x[2] for x in okx) / len(okx) if okx else None
        nulos = (len(ex) + len(fa) - len(okx) - len(okf)) / max(1, len(ex) + len(fa))
        L.append(f"| {m} | {f2(p[0])} | {f2(p[1])} | {f2(p[2])} | {'/'.join(f2(x) for x in antes)} | "
                 f"{f2(p050, 1)} | {f2(orden, 1)} | {'/'.join(f2(x) for x in q)} | {'/'.join(f2(x) for x in s)} | "
                 f"{f2(nulos, 1)} | {usd[m]:.3f} |")
    L.append("\n## Todas las respuestas (existe: 1/2/3)\n")
    for m in MODELOS:
        vs = [x for x in g.get((m, "existe"), []) if x]
        L.append(f"- **{m}**: " + ", ".join(f"{x[1]:.2f}/{x[2]:.2f}/{x[3]:.2f}" for x in vs))
    texto = "\n".join(L) + "\n"
    (nanogpt.AQUI / "resultados_afirmaciones.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--analizar", action="store_true")
    ap.add_argument("--max-usd", type=float, default=2.0)
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args()
    if not a.analizar:
        correr(a.max_usd, a.hilos)
    analizar()
