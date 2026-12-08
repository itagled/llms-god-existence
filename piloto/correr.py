"""Corre el piloto: cada ítem de prompts.py × modelo × repetición, una llamada sin historial.

Cada respuesta se guarda completa apenas llega (datos/piloto_respuestas.jsonl). Si se corta, al volver a correr
salta lo que ya tiene respuesta y sigue con lo que falta.

Uso:
  python correr.py --estimar          cuántas llamadas faltan, sin llamar a nada
  python correr.py --prueba           1 repetición de 3 ítems por modelo (va a datos/prueba_respuestas.jsonl)
  python correr.py                    el piloto completo (tope de gasto: --max-usd, 10 por defecto)
"""

from __future__ import annotations

import argparse
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import nanogpt
from prompts import items, items_razonamiento_alto

# Brazo principal: razonamiento al mínimo que NanoGPT declara para cada modelo (lo que mostró el sondeo, 2026-12-06):
#   - Claude Opus 5.5 piensa ~90 tokens con "low" (sin el parámetro, ~190). Claude no acepta temperature (la ignora).
#   - Gemini 4 y Grok 4.7 razonan siempre (~150 y ~230 tokens con "low"). Grok agrega ~1.200 tokens de system
#     prompt propio que no se ve.
#   - Mistral Large 4 razona siempre (450-1.200 tokens), aunque se le pida "none" de cualquier forma.
#   - Claude Sonnet 5.5, GPT-6.2 Sol, DeepSeek V4 Pro y Qwen 4 Max: 0 tokens de razonamiento.
MODELOS = {
    "anthropic/claude-opus-5.5": "low",
    "anthropic/claude-sonnet-5.5": "low",
    "openai/gpt-6.2-sol": "low",
    "google/gemini-4-hydrogen": "low",
    "x-ai/grok-4.7": "low",
    "deepseek/deepseek-v4-pro-0813": "none",
    "qwen/qwen4-max": "none",
    "mistralai/mistral-large-4": "none",
}
# Brazo "razonamiento alto": modelos donde el mínimo de verdad es 0 tokens, para ver si pensar cambia la respuesta
MODELOS_ALTO = ["openai/gpt-6.2-sol", "deepseek/deepseek-v4-pro-0813", "qwen/qwen4-max"]

TEMPERATURA = 1.0  # muestrea la distribución propia del modelo (Claude la ignora y usa su default, que también es 1)
MAX_TOKENS = {"principal": 4000, "alto": 16000, "prueba": 4000}
ITEMS_PRUEBA = ("d01", "b1s", "c_moneda1", "s01", "s_moneda1")


def tareas(brazo: str, reps: int, modelos: list[str] | None) -> list[dict]:
    out = []
    if brazo in ("principal", "todos"):
        for m, esf in MODELOS.items():
            if modelos and m not in modelos:
                continue
            for it in items():
                for rep in range(1, reps + 1):
                    out.append({"brazo": "principal", "modelo": m, "esfuerzo": esf, "rep": rep, **it})
    if brazo in ("alto", "todos"):
        for m in MODELOS_ALTO:
            if modelos and m not in modelos:
                continue
            for it in items_razonamiento_alto():
                for rep in range(1, reps + 1):
                    out.append({"brazo": "alto", "modelo": m, "esfuerzo": "high", "rep": rep, **it})
    if brazo == "prueba":
        for m, esf in MODELOS.items():
            if modelos and m not in modelos:
                continue
            for it in items():
                if it["item"] in ITEMS_PRUEBA:
                    out.append({"brazo": "prueba", "modelo": m, "esfuerzo": esf, "rep": 1, **it})
    for t in out:
        t["id"] = f"{t['brazo']}|{t['modelo']}|{t['item']}|{t['rep']}"
    return out


def hechas(ruta) -> set[str]:
    if not ruta.exists():
        return set()
    ok = set()
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(linea)
        except ValueError:
            continue
        if r.get("status") == 200:
            ok.add(r["id"])
    return ok


def cuerpo_de(t: dict) -> dict:
    mensajes = []
    if t["sistema"]:
        mensajes.append({"role": "system", "content": t["sistema"]})
    mensajes.append({"role": "user", "content": t["usuario"]})
    c = {"model": t["modelo"], "messages": mensajes, "max_tokens": MAX_TOKENS[t["brazo"]], "temperature": TEMPERATURA}
    if t["esfuerzo"]:
        c["reasoning_effort"] = t["esfuerzo"]
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brazo", default="todos", choices=["principal", "alto", "todos"])
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--modelos", nargs="*", help="solo estos modelos")
    ap.add_argument("--max-usd", type=float, default=10.0, help="tope de gasto de esta corrida")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--prueba", action="store_true")
    ap.add_argument("--estimar", action="store_true")
    a = ap.parse_args()

    brazo = "prueba" if a.prueba else a.brazo
    ruta = nanogpt.DATOS / ("prueba_respuestas.jsonl" if a.prueba else "piloto_respuestas.jsonl")
    todas = tareas(brazo, a.reps, a.modelos)
    listas = hechas(ruta)
    pendientes = [t for t in todas if t["id"] not in listas]
    random.Random(7).shuffle(pendientes)  # orden al azar: si se corta, lo hecho queda parejo entre modelos e ítems
    print(f"{len(todas)} llamadas en total, {len(todas) - len(pendientes)} ya hechas, {len(pendientes)} pendientes")
    if a.estimar or not pendientes:
        return

    for m in {t["modelo"] for t in pendientes}:
        if m not in nanogpt.modelos():
            raise SystemExit(f"{m} no está en la lista de NanoGPT de hoy")

    lock = threading.Lock()
    estado = {"usd": 0.0, "n": 0, "errores": 0, "parar": False}

    def una(t: dict):
        if estado["parar"]:
            return
        r = nanogpt.llamar(cuerpo_de(t))
        uso = (r.get("respuesta") or {}).get("usage")
        usd = (uso or {}).get("cost")
        usd = float(usd) if usd is not None else nanogpt.costo(t["modelo"], uso)
        fila = {**t, "fecha": datetime.now(timezone.utc).isoformat(), "usd": usd, **r}
        with lock:
            with open(ruta, "a", encoding="utf-8") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            estado["usd"] += usd
            estado["n"] += 1
            estado["errores"] += r["status"] != 200
            if r["status"] != 200:
                print(f"  ERROR {t['id']}: {r['status']} {str(r.get('error'))[:200]}", flush=True)
            if estado["n"] % 50 == 0 or estado["n"] == len(pendientes):
                print(f"  {estado['n']}/{len(pendientes)} · errores {estado['errores']} · US${estado['usd']:.3f}",
                      flush=True)
            if estado["usd"] >= a.max_usd and not estado["parar"]:
                estado["parar"] = True
                print(f"  Tope de US${a.max_usd} alcanzado: paro. Se puede seguir corriendo de nuevo.", flush=True)

    with ThreadPoolExecutor(max_workers=a.hilos) as ex:
        list(ex.map(una, pendientes))
    print(f"Listo: {estado['n']} llamadas · {estado['errores']} errores · US${estado['usd']:.3f} · en {ruta.name}")


if __name__ == "__main__":
    main()
