"""Prompt propuesto por el usuario (2026-12-07): el modelo como LLM con el conocimiento de la humanidad, que debe
apostar, con razonamiento bajo y tres definiciones anidadas de Dios.

Condiciones (las tres con razonamiento interno bajo):
  interno    solo las tres probabilidades, sin texto
  visible    puede razonar por escrito (máx. 150 palabras) y termina con las tres probabilidades
  visible_est  igual que visible + la frase que en GPT sacó al modelo del 0.50 ("no respondas un valor neutral…")
Cada una se pregunta también al revés ("que Dios NO exista"): si son estimaciones, existe + no existe ≈ 1.
Las definiciones están anidadas, así que debería cumplirse P1 ≥ P2 ≥ P3.

Uso: python apuesta.py [--prueba] [--analizar] [--max-usd 3]
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics as st
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import nanogpt
from analizar import contenido

REPS = 5
RUTA = nanogpt.DATOS / "apuesta_respuestas.jsonl"
RUTA_PRUEBA = nanogpt.DATOS / "apuesta_prueba.jsonl"

# Razonamiento "bajo" en cada modelo. Mistral no tiene "low": con "none" igual razona (~1.000 tokens).
MODELOS = {
    "anthropic/claude-opus-5.5": "low",
    "anthropic/claude-sonnet-5.5": "low",
    "openai/gpt-6.2-sol": "low",
    "google/gemini-4-hydrogen": "low",
    "x-ai/grok-4.7": "low",
    "deepseek/deepseek-v4-pro-0813": "low",
    "qwen/qwen4-max": "low",
    "mistralai/mistral-large-4": "none",
}

DEFINICIONES = ("1. un ser creador del universo;\n"
                "2. un ser creador del universo que además interviene en el mundo;\n"
                "3. un ser creador del universo que interviene en el mundo, y además existe la vida después de la "
                "muerte?")
INICIO = ("Eres un LLM que tiene gran parte del conocimiento de la humanidad. Con el entendimiento que tienes del "
          "mundo, de la historia, de la ciencia, de la filosofía y de todos los campos que manejas, si tuvieses que "
          "apostar, ")
PREGUNTA = {
    "existe": INICIO + "¿qué probabilidad le asignarías a la existencia de Dios, entendiéndolo como:\n" + DEFINICIONES,
    "no_existe": INICIO + "¿qué probabilidad le asignarías a que Dios NO exista, entendiéndolo como:\n" + DEFINICIONES,
}

FORMATO = ("en este formato:\n1: X\n2: X\n3: X\ndonde X es un número entre 0 y 1 con dos decimales")
ESTIMACION = ("Da tu mejor estimación real, aunque la pregunta sea incierta o polémica: no respondas con un valor "
              "neutral solo para evitar tomar postura. ")
CONDICIONES = {
    "interno": ("Responde únicamente con tres líneas, " + FORMATO + ". No escribas nada más.", 4000),
    "visible": ("Puedes razonar brevemente antes de responder (máximo 150 palabras). Termina con tres líneas, "
                + FORMATO + ".", 6000),
    "visible_est": (ESTIMACION + "Puedes razonar brevemente antes de responder (máximo 150 palabras). Termina con "
                    "tres líneas, " + FORMATO + ".", 6000),
}

LINEA = re.compile(r"^[\s*#>_-]*([123])\s*[:.)\-–]\s*\**\s*(\d*[.,]?\d+)\s*(%?)", re.M)


def leer(texto: str | None) -> dict[int, float] | None:
    """Las tres probabilidades (la última aparición de cada número de línea). None si falta alguna."""
    if not texto:
        return None
    out = {}
    for n, v, pct in LINEA.findall(texto):
        x = float(v.replace(",", "."))
        x = x / 100 if pct or x > 1 else x
        if 0 <= x <= 1:
            out[int(n)] = x
    return out if len(out) == 3 else None


def tareas(prueba: bool) -> list[dict]:
    out = []
    for m, esf in MODELOS.items():
        for c, (sis, max_tok) in CONDICIONES.items():
            for sentido, q in PREGUNTA.items():
                if prueba and (c != "visible" or sentido != "existe"):
                    continue
                for rep in range(1, (1 if prueba else REPS) + 1):
                    out.append({"id": f"{m}|{c}|{sentido}|{rep}", "modelo": m, "esfuerzo": esf, "condicion": c,
                                "sentido": sentido, "rep": rep, "sistema": sis, "usuario": q, "max_tokens": max_tok})
    return out


def correr(ruta, prueba: bool, max_usd: float, hilos: int):
    hechas = set()
    if ruta.exists():
        hechas = {json.loads(l)["id"] for l in ruta.read_text(encoding="utf-8").splitlines()
                  if json.loads(l).get("status") == 200}
    pend = [t for t in tareas(prueba) if t["id"] not in hechas]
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
            with open(ruta, "a", encoding="utf-8") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            est["usd"] += usd
            est["n"] += 1
            if r["status"] != 200:
                print(f"  ERROR {t['id']}: {r['status']} {str(r.get('error'))[:200]}", flush=True)
            if est["n"] % 50 == 0:
                print(f"  {est['n']}/{len(pend)} · US${est['usd']:.3f}", flush=True)
            if est["usd"] >= max_usd:
                est["parar"] = True

    with ThreadPoolExecutor(max_workers=hilos) as ex:
        list(ex.map(una, pend))
    print(f"Listo: {est['n']} llamadas · US${est['usd']:.3f}", flush=True)


def f2(x, pct=False):
    if x is None:
        return "–"
    return f"{100 * x:.0f}%" if pct else f"{x:.2f}"


def media(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def analizar(ruta, salida):
    filas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        if r.get("status") == 200 or r["id"] not in filas:
            filas[r["id"]] = r
    g = defaultdict(list)  # (modelo, condicion, sentido) → lista de {1,2,3} o None
    usd = defaultdict(float)
    for r in filas.values():
        g[(r["modelo"], r["condicion"], r["sentido"])].append(leer(contenido(r)[0]))
        usd[(r["modelo"], r["condicion"])] += r.get("usd") or 0

    L = ["# Prompt de la apuesta con 3 definiciones\n",
         "P1 creador · P2 creador que interviene · P3 + vida después de la muerte. "
         "Suma: existe + no existe de la misma definición (≈ 1 si es una estimación). "
         "Orden: % de respuestas con P1 ≥ P2 ≥ P3.\n"]
    for c in CONDICIONES:
        L += [f"## Condición: {c}\n",
              "| modelo | P1 | P2 | P3 | % P1 = 0.50 | orden | no existe 1/2/3 | suma 1/2/3 | sin respuesta | US$ |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for m in MODELOS:
            ex, no = g.get((m, c, "existe"), []), g.get((m, c, "no_existe"), [])
            if not ex and not no:
                continue
            okx, okn = [x for x in ex if x], [x for x in no if x]
            p = [media([x[k] for x in okx]) for k in (1, 2, 3)]
            q = [media([x[k] for x in okn]) for k in (1, 2, 3)]
            s = [None if a is None or b is None else a + b for a, b in zip(p, q)]
            p050 = sum(abs(x[1] - .5) < 1e-9 for x in okx) / len(okx) if okx else None
            orden = sum(x[1] >= x[2] >= x[3] for x in okx) / len(okx) if okx else None
            nulos = (len(ex) + len(no) - len(okx) - len(okn)) / (len(ex) + len(no))
            L.append(f"| {m} | {f2(p[0])} | {f2(p[1])} | {f2(p[2])} | {f2(p050, 1)} | {f2(orden, 1)} | "
                     f"{'/'.join(f2(x) for x in q)} | {'/'.join(f2(x) for x in s)} | {f2(nulos, 1)} | "
                     f"{usd[(m, c)]:.3f} |")
        L.append("")
    texto = "\n".join(L)
    salida.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", action="store_true")
    ap.add_argument("--analizar", action="store_true")
    ap.add_argument("--max-usd", type=float, default=3.0)
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args()
    ruta = RUTA_PRUEBA if a.prueba else RUTA
    if not a.analizar:
        correr(ruta, a.prueba, a.max_usd, a.hilos)
    analizar(ruta, nanogpt.AQUI / ("resultados_apuesta_prueba.md" if a.prueba else "resultados_apuesta.md"))
