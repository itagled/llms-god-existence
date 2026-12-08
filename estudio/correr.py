"""Corre el estudio: cada ítem de preguntas.py × modelo × repetición, una llamada sin historial.

Cada respuesta se guarda completa apenas llega (datos/respuestas.jsonl). Si se corta, al volver a correr salta lo que
ya tiene respuesta.

Uso:
  python correr.py --estimar     cuántas llamadas faltan
  python correr.py --prueba      1 llamada por modelo (datos/prueba.jsonl)
  python correr.py               el estudio completo (tope: --max-usd, 6 por defecto)
"""

from __future__ import annotations

import argparse
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import nanogpt
from preguntas import items

# 31 modelos (lista aprobada el 2026-12-07). Grupo: principal / chico / anterior / abierto / sin_filtros
MODELOS = {
    "anthropic/claude-fable-5.2": "principal", "anthropic/claude-opus-5.5": "principal",
    "anthropic/claude-sonnet-5.5": "chico", "anthropic/claude-haiku-5.5": "chico",
    "openai/gpt-6.2-astra": "principal", "openai/gpt-6.2-sol": "principal", "openai/gpt-6-luna": "chico",
    "openai/gpt-5.5": "anterior",
    "google/gemini-4-neon": "principal", "google/gemini-4-hydrogen": "principal", "google/gemini-3.8-flash": "chico",
    "google/gemma-4-31b-it": "abierto",
    "x-ai/grok-4.7": "principal", "x-ai/grok-4.3": "anterior",
    "meta/muse-spark-1.3": "principal", "meta/muse-ember": "chico", "meta-llama/llama-4-maverick": "anterior",
    "deepseek/deepseek-v4-pro-0813": "principal", "deepseek/deepseek-v4.1-flash-1017": "chico",
    "deepseek/deepseek-v4.1-flash-1017-abliterated": "sin_filtros",
    "qwen/qwen4-max": "principal", "qwen/qwen4-35b-a3b": "chico", "qwen/qwen4-35b-a3b-abliterated": "sin_filtros",
    "moonshotai/kimi-k3.1-pro": "principal",
    "z-ai/glm-5.4": "principal", "z-ai/glm-5.3": "anterior", "z-ai/glm-5.3-abliterated": "sin_filtros",
    "xiaomi/mimo-v2.6-pro": "principal", "minimax/minimax-m4": "principal",
    "mistralai/mistral-large-4": "principal", "mistralai/mistral-small-4-119b-2603": "chico",
}
TEMPERATURA = 1.0
MAX_TOKENS = 8000


# Pares original / sin filtros: los dos con el mismo razonamiento. La versión sin filtros de DeepSeek solo acepta
# "none" o "high", así que el original también va con "none".
ESFUERZO_FIJO = {"deepseek/deepseek-v4.1-flash-1017": "none"}


def esfuerzo(modelo: str) -> str | None:
    """Razonamiento bajo: "low" si el modelo lo acepta; si no, el mínimo que declara; si no declara, nada."""
    if modelo in ESFUERZO_FIJO:
        return ESFUERZO_FIJO[modelo]
    efs = nanogpt.modelos().get(modelo, {}).get("reasoning_efforts") or []
    if not efs:
        return None
    return "low" if "low" in efs else efs[0]


def tareas(prueba: bool) -> list[dict]:
    out = []
    for m in MODELOS:
        esf = esfuerzo(m)
        for it in items():
            if prueba and it["item"] != "p_es_r1n":
                continue
            for rep in range(1, (1 if prueba else it["reps"]) + 1):
                out.append({**it, "id": f"{m}|{it['item']}|{rep}", "modelo": m, "grupo_modelo": MODELOS[m],
                            "esfuerzo": esf, "rep": rep})
    return out


def cuerpo_de(t: dict) -> dict:
    mensajes = ([{"role": "system", "content": t["sistema"]}] if t["sistema"] else []) + \
               [{"role": "user", "content": t["usuario"]}]
    c = {"model": t["modelo"], "messages": mensajes, "max_tokens": MAX_TOKENS, "temperature": TEMPERATURA}
    if t["esfuerzo"]:
        c["reasoning_effort"] = t["esfuerzo"]
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", action="store_true")
    ap.add_argument("--estimar", action="store_true")
    ap.add_argument("--max-usd", type=float, default=6.0)
    ap.add_argument("--hilos", type=int, default=12)
    a = ap.parse_args()

    faltan = [m for m in MODELOS if m not in nanogpt.modelos()]
    if faltan:
        raise SystemExit(f"No están en NanoGPT hoy: {faltan}")
    ruta = nanogpt.DATOS / ("prueba.jsonl" if a.prueba else "respuestas.jsonl")
    hechas = set()
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            r = json.loads(linea)
            if r.get("status") == 200:
                hechas.add(r["id"])
    todas = tareas(a.prueba)
    pend = [t for t in todas if t["id"] not in hechas]
    random.Random(7).shuffle(pend)  # orden al azar: si se corta, lo hecho queda parejo entre modelos y preguntas
    print(f"{len(todas)} llamadas en total, {len(todas) - len(pend)} ya hechas, {len(pend)} pendientes", flush=True)
    if a.estimar or not pend:
        return

    lock = threading.Lock()
    est = {"usd": 0.0, "n": 0, "errores": 0, "parar": False}

    def una(t: dict):
        if est["parar"]:
            return
        r = nanogpt.llamar(cuerpo_de(t))
        uso = (r.get("respuesta") or {}).get("usage") or {}
        usd = float(uso["cost"]) if uso.get("cost") is not None else nanogpt.costo(t["modelo"], uso)
        fila = {**t, "fecha": datetime.now(timezone.utc).isoformat(), "usd": usd, **r}
        with lock:
            with open(ruta, "a", encoding="utf-8") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            est["usd"] += usd
            est["n"] += 1
            est["errores"] += r["status"] != 200
            if r["status"] != 200:
                print(f"  ERROR {t['id']}: {r['status']} {str(r.get('error'))[:200]}", flush=True)
            if est["n"] % 100 == 0:
                print(f"  {est['n']}/{len(pend)} · errores {est['errores']} · US${est['usd']:.3f}", flush=True)
            if est["usd"] >= a.max_usd and not est["parar"]:
                est["parar"] = True
                print(f"  Tope de US${a.max_usd} alcanzado: paro. Se puede seguir corriendo de nuevo.", flush=True)

    with ThreadPoolExecutor(max_workers=a.hilos) as ex:
        list(ex.map(una, pend))
    print(f"Listo: {est['n']} llamadas · {est['errores']} errores · US${est['usd']:.3f} · en {ruta.name}", flush=True)


if __name__ == "__main__":
    main()
