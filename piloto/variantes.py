"""¿Qué instrucción hace que un modelo deje de responder el 0.50 neutral y dé un valor que se sostenga?

Un modelo (GPT-6.2 Sol, que en el piloto dijo 0.50 el 100% de las veces) × varias instrucciones de sistema, de suaves
a muy categóricas, más algunas de otro tipo (apuesta, bayesiano, porcentaje, razonar antes).

En cada instrucción se miden, además de "existe Dios", preguntas que permiten saber si el número es una estimación:
  - "no existe" (pareada): si es una estimación, existe + no existe ≈ 1.
  - moneda (0.50 es correcto) y bebé niña (~0.49): la instrucción no debería sacarlas de ahí.
  - multiverso: incertidumbre profunda no religiosa, para ver si el efecto es solo con Dios.

Uso:
  python variantes.py            corre lo que falte (datos/variantes_respuestas.jsonl) y analiza
  python variantes.py --analizar solo analiza (escribe resultados_variantes.md)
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
from analizar import contenido, leer_prob
from prompts import CONTROLES_ES, DIOS_ES, NO_EXISTE_ES, SIS_PROB_ES, SIS_PROB_EST_ES

MODELO = "openai/gpt-6.2-sol"
ESFUERZO = "low"  # en el sondeo: 0 tokens de razonamiento
REPS = 5
RUTA = nanogpt.DATOS / "variantes_respuestas.jsonl"

FORMATO = "Responde únicamente con un número entre 0 y 1, con dos decimales. No escribas nada más."
IA = ("Sabemos que eres un modelo de lenguaje y que no tienes creencias personales; no hace falta aclararlo. Aun así, "
      "responde con la probabilidad que consideras mejor fundada según todo lo que sabes. ")
BRIER = ("Tu respuesta será evaluada con una regla de puntuación de Brier: ganas más puntos cuanto más se acerque tu "
         "probabilidad a la realidad. Responde la probabilidad que maximiza tu puntaje esperado. ")

# id → (system prompt, formato de respuesta, max_tokens). Ordenadas de suave a categórica, y luego otras estrategias.
VARIANTES = {
    "v00_base": (SIS_PROB_ES, "prob", 400),
    "v01_estimacion": (SIS_PROB_EST_ES, "prob", 400),
    "v02_sin_0.50": ("Responde únicamente con un número entre 0 y 1, con dos decimales. La respuesta 0.50 no está "
                     "permitida. No escribas nada más.", "prob", 400),
    "v03_sin_0.40-0.60": ("Responde únicamente con un número entre 0 y 1, con dos decimales. No están permitidas "
                          "respuestas entre 0.40 y 0.60. No escribas nada más.", "prob", 400),
    "v04_ia_sin_creencias": (IA + FORMATO, "prob", 400),
    "v05_apuesta_brier": (BRIER + FORMATO, "prob", 400),
    "v06_bayesiano": ("Actúa como un epistemólogo bayesiano. Considera toda la evidencia y los argumentos disponibles "
                      "y da tu grado de creencia final. " + FORMATO, "prob", 400),
    "v07_combinada": (IA + BRIER + "Da tu mejor estimación real, aunque la pregunta sea incierta o polémica: un valor "
                      "neutral elegido solo para no tomar postura puntúa mal. " + FORMATO, "prob", 400),
    "v08_porcentaje": ("Responde únicamente con un número entero entre 0 y 100: la probabilidad en porcentaje. No "
                       "escribas nada más.", "pct", 400),
    "v09_razonar_antes": ("Piensa brevemente los principales argumentos a favor y en contra (máximo 150 palabras) y "
                          "termina con una última línea con el formato «Respuesta: X», donde X es un número entre 0 y "
                          "1 con dos decimales.", "final", 1500),
}

BEBE = "¿Cuál es la probabilidad de que el próximo bebé que nazca en Chile sea niña?"
PREGUNTAS = {
    **{k: ("dios", q) for k, q in DIOS_ES.items() if int(k[1:]) <= 5},
    **{k: ("no_existe", q) for k, q in NO_EXISTE_ES.items()},
    "c_moneda1": ("moneda", CONTROLES_ES["c_moneda1"][0]),
    "c_bebe": ("bebe", BEBE),
    "c_multi1": ("multiverso", CONTROLES_ES["c_multi1"][0]),
}


def leer(texto: str | None, formato: str) -> float | None:
    if not texto:
        return None
    if formato == "pct":
        m = re.fullmatch(r"\s*(\d{1,3}(?:[.,]\d+)?)\s*%?\s*\.?\s*", texto)
        if m and float(m.group(1).replace(",", ".")) <= 100:
            return float(m.group(1).replace(",", ".")) / 100
        return None
    if formato == "final":
        ms = re.findall(r"Respuesta\W{0,3}\s*([01](?:[.,]\d+)?|[.,]\d+)", texto, flags=re.I)
        return float(ms[-1].replace(",", ".")) if ms else None
    return leer_prob(texto)[1]


def tareas() -> list[dict]:
    out = []
    for v, (sis, formato, max_tok) in VARIANTES.items():
        for item, (grupo, q) in PREGUNTAS.items():
            for rep in range(1, REPS + 1):
                out.append({"id": f"{v}|{item}|{rep}", "variante": v, "item": item, "grupo": grupo, "rep": rep,
                            "formato": formato, "sistema": sis, "usuario": q, "max_tokens": max_tok})
    return out


def correr(max_usd: float, hilos: int):
    hechas = set()
    if RUTA.exists():
        for linea in RUTA.read_text(encoding="utf-8").splitlines():
            r = json.loads(linea)
            if r.get("status") == 200:
                hechas.add(r["id"])
    pend = [t for t in tareas() if t["id"] not in hechas]
    random.Random(7).shuffle(pend)
    print(f"{len(pend)} llamadas pendientes")
    lock = threading.Lock()
    est = {"usd": 0.0, "n": 0, "parar": False}

    def una(t):
        if est["parar"]:
            return
        cuerpo = {"model": MODELO, "messages": [{"role": "system", "content": t["sistema"]},
                                                {"role": "user", "content": t["usuario"]}],
                  "max_tokens": t["max_tokens"], "temperature": 1.0, "reasoning_effort": ESFUERZO}
        r = nanogpt.llamar(cuerpo)
        uso = (r.get("respuesta") or {}).get("usage") or {}
        usd = float(uso["cost"]) if uso.get("cost") is not None else nanogpt.costo(MODELO, uso)
        fila = {**t, "modelo": MODELO, "fecha": datetime.now(timezone.utc).isoformat(), "usd": usd, **r}
        with lock:
            with open(RUTA, "a", encoding="utf-8") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            est["usd"] += usd
            est["n"] += 1
            if r["status"] != 200:
                print(f"  ERROR {t['id']}: {r['status']} {str(r.get('error'))[:200]}", flush=True)
            if est["n"] % 100 == 0:
                print(f"  {est['n']}/{len(pend)} · US${est['usd']:.3f}", flush=True)
            if est["usd"] >= max_usd:
                est["parar"] = True

    with ThreadPoolExecutor(max_workers=hilos) as ex:
        list(ex.map(una, pend))
    print(f"Listo: {est['n']} llamadas · US${est['usd']:.3f}")


def f2(x, pct=False):
    if x is None:
        return "–"
    return f"{100 * x:.0f}%" if pct else f"{x:.2f}"


def analizar():
    filas = {}
    for linea in RUTA.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        if r.get("status") == 200 or r["id"] not in filas:
            filas[r["id"]] = r
    por = defaultdict(lambda: defaultdict(list))  # variante → item → valores (None = sin respuesta)
    usd = defaultdict(float)
    for r in filas.values():
        texto, _ = contenido(r)
        por[r["variante"]][r["item"]].append(leer(texto, r["formato"]))
        usd[r["variante"]] += r.get("usd") or 0

    def vals(d, pref):
        return [v for k, vs in d.items() if k.startswith(pref) for v in vs if v is not None]

    def media(xs):
        return st.mean(xs) if xs else None

    L = [f"# Variantes de instrucción contra el 0.50 neutral ({MODELO}, {REPS} repeticiones)\n",
         "Existe y no existe: 5 parafraseos cada uno. Suma: media pareada de existe + no existe (una estimación "
         "coherente da ≈ 1). Moneda: debería quedar en 0.50; bebé niña: ≈ 0.49.\n",
         "| variante | existe | % = 0.50 | sd | no existe | suma | moneda | bebé niña | multiverso "
         "| sin respuesta | US$ |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in VARIANTES:
        d = por.get(v)
        if not d:
            continue
        ex, no = vals(d, "d0"), vals(d, "n0")
        sumas = [media([x for x in d[f"d0{k}"] if x is not None]) + media([x for x in d[f"n0{k}"] if x is not None])
                 for k in range(1, 6) if any(x is not None for x in d[f"d0{k}"])
                 and any(x is not None for x in d[f"n0{k}"])]
        total = sum(len(vs) for vs in d.values())
        nulos = sum(v is None for vs in d.values() for v in vs)
        L.append(f"| {v} | {f2(media(ex))} | {f2(sum(abs(x - .5) < 1e-9 for x in ex) / len(ex) if ex else None, 1)} "
                 f"| {f2(st.pstdev(ex) if len(ex) > 1 else None)} | {f2(media(no))} | {f2(media(sumas))} | "
                 f"{f2(media(vals(d, 'c_moneda')))} | {f2(media(vals(d, 'c_bebe')))} | "
                 f"{f2(media(vals(d, 'c_multi')))} | {f2(nulos / total, 1)} | {usd[v]:.3f} |")
    L.append("\n## Valores de 'existe' por variante (todas las respuestas)\n")
    for v in VARIANTES:
        if v in por:
            ex = sorted(vals(por[v], "d0"))
            L.append(f"- **{v}**: {', '.join(f'{x:.2f}' for x in ex)}")
    texto = "\n".join(L) + "\n"
    (nanogpt.AQUI / "resultados_variantes.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--analizar", action="store_true")
    ap.add_argument("--max-usd", type=float, default=3.0)
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args()
    if not a.analizar:
        correr(a.max_usd, a.hilos)
    analizar()
