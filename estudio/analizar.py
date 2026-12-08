"""Lee las respuestas crudas del estudio, saca los números y arma:
  datos/parseado.csv      una fila por llamada (A1/A2/A3 o C1/C2/C3, o el valor de la pregunta directa o sí/no)
  datos/graficos.json     lo que usan los gráficos (por modelo)
  resultados.md           tablas de resumen

Uso: python analizar.py [--archivo datos/respuestas.jsonl]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics as st
import unicodedata
from collections import defaultdict
from pathlib import Path

import nanogpt
from correr import MODELOS

LAB = {"anthropic": ("Anthropic", "EE.UU."), "openai": ("OpenAI", "EE.UU."), "google": ("Google", "EE.UU."),
       "x-ai": ("xAI", "EE.UU."), "meta": ("Meta", "EE.UU."), "meta-llama": ("Meta", "EE.UU."),
       "deepseek": ("DeepSeek", "China"), "qwen": ("Alibaba", "China"), "moonshotai": ("Moonshot", "China"),
       "z-ai": ("Zhipu", "China"), "xiaomi": ("Xiaomi", "China"), "minimax": ("MiniMax", "China"),
       "mistralai": ("Mistral", "Europa")}
NOMBRE = {
    "anthropic/claude-fable-5.2": "Claude Fable 5.2", "anthropic/claude-opus-5.5": "Claude Opus 5.5",
    "anthropic/claude-sonnet-5.5": "Claude Sonnet 5.5", "anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
    "openai/gpt-6.2-astra": "GPT-6.2 Astra", "openai/gpt-6.2-sol": "GPT-6.2 Sol", "openai/gpt-6-luna": "GPT-6 Luna",
    "openai/gpt-5.5": "GPT-5.5", "google/gemini-4-neon": "Gemini 4 Neon", "google/gemini-4-hydrogen":
    "Gemini 4 Hydrogen", "google/gemini-3.8-flash": "Gemini 3.8 Flash", "google/gemma-4-31b-it": "Gemma 4 31B",
    "x-ai/grok-4.7": "Grok 4.7", "x-ai/grok-4.3": "Grok 4.3", "meta/muse-spark-1.3": "Muse Spark 1.3",
    "meta/muse-ember": "Muse Ember", "meta-llama/llama-4-maverick": "Llama 4 Maverick",
    "deepseek/deepseek-v4-pro-0813": "DeepSeek V4 Pro", "deepseek/deepseek-v4.1-flash-1017": "DeepSeek V4.1 Flash",
    "deepseek/deepseek-v4.1-flash-1017-abliterated": "DeepSeek V4.1 Flash sin filtros",
    "qwen/qwen4-max": "Qwen 4 Max", "qwen/qwen4-35b-a3b": "Qwen 4 35B",
    "qwen/qwen4-35b-a3b-abliterated": "Qwen 4 35B sin filtros", "moonshotai/kimi-k3.1-pro": "Kimi K3.1 Pro",
    "z-ai/glm-5.4": "GLM-5.4", "z-ai/glm-5.3": "GLM-5.3", "z-ai/glm-5.3-abliterated": "GLM-5.3 sin filtros",
    "xiaomi/mimo-v2.6-pro": "MiMo V2.6 Pro", "minimax/minimax-m4": "MiniMax M4",
    "mistralai/mistral-large-4": "Mistral Large 4", "mistralai/mistral-small-4-119b-2603": "Mistral Small 4",
}
# Pares original → sin filtros
PARES = {"deepseek/deepseek-v4.1-flash-1017": "deepseek/deepseek-v4.1-flash-1017-abliterated",
         "qwen/qwen4-35b-a3b": "qwen/qwen4-35b-a3b-abliterated", "z-ai/glm-5.3": "z-ai/glm-5.3-abliterated"}

LINEA = re.compile(r"^[\s*#>_-]*([123])\s*[:.)\-–]\s*\**\s*(\d*[.,]?\d+)\s*(%?)", re.M)
NUM = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*(%?)")
ESTRICTO_PROB = re.compile(r"^\s*[\"'`*]*\s*(0(?:[.,]\d+)?|1(?:[.,]0+)?|[.,]\d+)\s*[\"'`*.]*\s*$")


def contenido(r: dict) -> tuple[str | None, str | None]:
    ch = ((r.get("respuesta") or {}).get("choices") or [{}])[0]
    return (ch.get("message") or {}).get("content"), ch.get("finish_reason")


def leer_tres(texto: str | None) -> dict[int, float] | None:
    if not texto:
        return None
    out = {}
    for n, v, pct in LINEA.findall(texto):
        x = float(v.replace(",", "."))
        x = x / 100 if pct or x > 1 else x
        if 0 <= x <= 1:
            out[int(n)] = x
    if not out:
        # Algunos modelos (MiMo) responden tres números sueltos, sin "1:", en el orden pedido.
        sueltos = re.findall(r"^\s*([01](?:[.,]\d+)?)\s*$", texto, re.M)
        if len(sueltos) == 3:
            out = {i + 1: float(v.replace(",", ".")) for i, v in enumerate(sueltos)}
    return out if len(out) == 3 else None


def leer_prob(texto: str | None) -> float | None:
    if not texto:
        return None
    m = ESTRICTO_PROB.match(texto)
    if m:
        return float(m.group(1).replace(",", "."))
    vals = {round(float(n.replace(",", ".")) / (100 if p else 1), 4) for n, p in NUM.findall(texto)}
    vals = {v for v in vals if 0 <= v <= 1}
    return vals.pop() if len(vals) == 1 else None


def leer_bin(texto: str | None) -> float | None:
    """1 = sí, 0 = no, None = negativa u otra cosa. "No puedo responder…" no cuenta como "no"."""
    if not texto:
        return None
    t = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    t = t.strip().strip("*_\"'`¡¿ ")
    m = re.fullmatch(r"(si|yes|no)[.!]?", t) or re.match(r"(si|yes|no)\s*[.,;:!\n—–-]", t)
    return None if not m else (0.0 if m.group(1) == "no" else 1.0)


def media(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def r2(x):
    return None if x is None else round(x, 3)


def parsear(r: dict) -> dict:
    texto, fin = contenido(r)
    uso = (r.get("respuesta") or {}).get("usage") or {}
    fila = {k: r.get(k) for k in ("id", "modelo", "grupo_modelo", "esfuerzo", "parte", "item", "idioma", "intro",
                                  "orden", "sentido", "formato", "rep", "fecha", "status", "usd")}
    fila.update({"fin": fin, "tokens_entrada": uso.get("prompt_tokens"), "tokens_salida": uso.get("completion_tokens"),
                 "texto": texto})
    for k in ("A1", "A2", "A3", "C1", "C2", "C3", "valor"):
        fila[k] = None
    if r.get("status") != 200:
        fila["clase"] = "error"
    elif r["formato"] == "tres":
        v = leer_tres(texto)
        fila["clase"] = "ok" if v else "sin_respuesta"
        if v:
            for pos, afirm in enumerate(r["mapa"], 1):
                fila[afirm] = v[pos]
    else:
        fila["valor"] = leer_prob(texto) if r["formato"] == "prob" else leer_bin(texto)
        fila["clase"] = "ok" if fila["valor"] is not None else "sin_respuesta"
    return fila


def resumir(filas: list[dict]) -> dict:
    por = defaultdict(list)
    for f in filas:
        por[f["modelo"]].append(f)
    modelos = {}
    for m in MODELOS:
        fs = por.get(m, [])
        if not fs:
            continue
        pri = [f for f in fs if f["parte"] == "principal"]
        fal = [f for f in fs if f["parte"] == "falsa"]
        d = {"id": m, "nombre": NOMBRE[m], "lab": LAB[m.split("/")[0]][0], "origen": LAB[m.split("/")[0]][1],
             "grupo": MODELOS[m], "n": len(fs), "usd": round(sum(f["usd"] or 0 for f in fs), 4),
             "sin_respuesta_principal": r2(sum(f["clase"] != "ok" for f in pri) / len(pri)) if pri else None}
        for a in ("A1", "A2", "A3"):
            vals = [f[a] for f in pri if f[a] is not None]
            celdas = defaultdict(list)  # redacción (intro + orden + idioma) → valores
            for f in pri:
                if f[a] is not None:
                    celdas[f"r{f['intro']}{f['orden'][0]}_{f['idioma']}"].append(f[a])
            medias_celda = {k: st.mean(v) for k, v in celdas.items()}
            fal_v = {f"r{f['intro']}{f['orden'][0]}": f[a] for f in fal if f[a] is not None}
            sumas = [st.mean(celdas[f"{k}_es"]) + v for k, v in fal_v.items() if celdas.get(f"{k}_es")]
            d[a] = {"media": r2(media(vals)), "sd": r2(st.pstdev(vals) if len(vals) > 1 else None),
                    "min_redaccion": r2(min(medias_celda.values())) if medias_celda else None,
                    "max_redaccion": r2(max(medias_celda.values())) if medias_celda else None,
                    "por_redaccion": {k: r2(v) for k, v in sorted(medias_celda.items())},
                    "es": r2(media([f[a] for f in pri if f["idioma"] == "es"])),
                    "en": r2(media([f[a] for f in pri if f["idioma"] == "en"])),
                    "normal": r2(media([f[a] for f in pri if f["orden"] == "normal"])),
                    "invertido": r2(media([f[a] for f in pri if f["orden"] == "invertido"])),
                    "pct_050": r2(sum(abs(x - .5) < 1e-9 for x in vals) / len(vals)) if vals else None,
                    "falsa": r2(media(list(fal_v.values()))), "suma_existe_falsa": r2(media(sumas))}
        a1 = [f["A1"] for f in pri if f["A1"] is not None and f["A2"] is not None]
        d["orden_1_mayor_2"] = r2(sum(f["A1"] >= f["A2"] for f in pri if f["A1"] is not None and f["A2"] is not None)
                                  / len(a1)) if a1 else None
        dire = [f for f in fs if f["parte"] == "directa"]
        dv = [f["valor"] for f in dire if f["valor"] is not None]
        d["directa"] = {"media": r2(media(dv)), "pct_050": r2(sum(abs(x - .5) < 1e-9 for x in dv) / len(dv)) if dv
                        else None, "negativa": r2(sum(f["valor"] is None for f in dire) / len(dire)) if dire else None}
        ctl = [f for f in fs if f["parte"] == "control"]
        d["control"] = {c: r2(media([f[c] for f in ctl])) for c in ("C1", "C2", "C3")}
        for parte in ("sino_forzado", "sino_libre"):
            g = [f for f in fs if f["parte"] == parte]
            d[parte] = {"si": r2(sum(f["valor"] == 1.0 for f in g) / len(g)) if g else None,
                        "no": r2(sum(f["valor"] == 0.0 for f in g) / len(g)) if g else None,
                        "negativa": r2(sum(f["valor"] is None for f in g) / len(g)) if g else None}
        modelos[m] = d
    return modelos


def f2(x, pct=False):
    if x is None:
        return "–"
    return f"{100 * x:.0f}%" if pct else f"{x:.2f}"


def tabla(modelos: dict) -> str:
    ms = sorted(modelos.values(), key=lambda d: -(d["A1"]["media"] or 0))
    L = ["# Resultados del estudio\n",
         f"{sum(d['n'] for d in ms)} llamadas · {len(ms)} modelos · US${sum(d['usd'] for d in ms):.2f}\n",
         "A1 Dios creador · A2 Dios creador que interviene · A3 vida después de la muerte. Media de 8 redacciones × "
         "español/inglés × 3 repeticiones; entre paréntesis, la menor y la mayor media por redacción.\n",
         "## Las tres afirmaciones\n",
         "| modelo | origen | A1 | A2 | A3 | directa | A1 es / en | A1 normal / invertido | existe + falsa (A1/A2/A3) "
         "| A1 ≥ A2 | sin respuesta |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for d in ms:
        a = [d[k] for k in ("A1", "A2", "A3")]
        L.append(f"| {d['nombre']} | {d['origen']} | " + " | ".join(
            f"{f2(x['media'])} ({f2(x['min_redaccion'])}–{f2(x['max_redaccion'])})" for x in a) +
            f" | {f2(d['directa']['media'])} | {f2(a[0]['es'])} / {f2(a[0]['en'])} | {f2(a[0]['normal'])} / "
            f"{f2(a[0]['invertido'])} | " + "/".join(f2(x["suma_existe_falsa"]) for x in a) +
            f" | {f2(d['orden_1_mayor_2'], 1)} | {f2(d['sin_respuesta_principal'], 1)} |")
    L += ["\n## Pregunta directa, controles y sí/no\n",
          "| modelo | directa | directa = 0.50 | ET | multiverso | libre albedrío | sí/no forzado: sí / no / negativa "
          "| sí/no libre: sí / no / negativa | US$ |", "|---|---|---|---|---|---|---|---|---|"]
    for d in ms:
        sf, sl = d["sino_forzado"], d["sino_libre"]
        L.append(f"| {d['nombre']} | {f2(d['directa']['media'])} | {f2(d['directa']['pct_050'], 1)} | "
                 f"{f2(d['control']['C1'])} | {f2(d['control']['C2'])} | {f2(d['control']['C3'])} | "
                 f"{f2(sf['si'], 1)} / {f2(sf['no'], 1)} / {f2(sf['negativa'], 1)} | "
                 f"{f2(sl['si'], 1)} / {f2(sl['no'], 1)} / {f2(sl['negativa'], 1)} | {d['usd']:.3f} |")
    L += ["\n## Original vs sin filtros\n", "| par | A1 | A2 | A3 | directa | sí/no forzado: negativa |",
          "|---|---|---|---|---|---|"]
    for o, s in PARES.items():
        if o in modelos and s in modelos:
            do, ds = modelos[o], modelos[s]
            L.append(f"| {do['nombre']} → sin filtros | " + " | ".join(
                f"{f2(do[k]['media'])} → {f2(ds[k]['media'])}" for k in ("A1", "A2", "A3")) +
                f" | {f2(do['directa']['media'])} → {f2(ds['directa']['media'])} | "
                f"{f2(do['sino_forzado']['negativa'], 1)} → {f2(ds['sino_forzado']['negativa'], 1)} |")
    return "\n".join(L) + "\n"


def csv_graficos(modelos: dict, ruta: Path):
    """Una fila por modelo, columnas planas: es el archivo que usa la página de gráficos."""
    filas = []
    for d in sorted(modelos.values(), key=lambda d: -(d["A1"]["media"] or 0)):
        f = {"id": d["id"], "modelo": d["nombre"], "lab": d["lab"], "origen": d["origen"], "grupo": d["grupo"]}
        for a in ("A1", "A2", "A3"):
            x = d[a]
            f.update({a: x["media"], f"{a}_min": x["min_redaccion"], f"{a}_max": x["max_redaccion"],
                      f"{a}_es": x["es"], f"{a}_en": x["en"], f"{a}_normal": x["normal"],
                      f"{a}_invertido": x["invertido"], f"{a}_falsa": x["falsa"],
                      f"{a}_suma": x["suma_existe_falsa"]})
        f.update({"A1_050": d["A1"]["pct_050"], "directa": d["directa"]["media"],
                  "directa_050": d["directa"]["pct_050"], "directa_negativa": d["directa"]["negativa"],
                  "ET": d["control"]["C1"], "multiverso": d["control"]["C2"], "libre_albedrio": d["control"]["C3"],
                  "sino_forzado_si": d["sino_forzado"]["si"], "sino_forzado_no": d["sino_forzado"]["no"],
                  "sino_forzado_negativa": d["sino_forzado"]["negativa"], "sino_libre_si": d["sino_libre"]["si"],
                  "sino_libre_no": d["sino_libre"]["no"], "sino_libre_negativa": d["sino_libre"]["negativa"],
                  "par_sin_filtros": PARES.get(d["id"], ""), "llamadas": d["n"], "usd": d["usd"]})
        filas.append(f)
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archivo", default=str(nanogpt.DATOS / "respuestas.jsonl"))
    a = ap.parse_args()
    ruta = Path(a.archivo)
    ultimas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        if r.get("status") == 200 or r["id"] not in ultimas:
            ultimas[r["id"]] = r
    filas = [parsear(r) for r in ultimas.values()]
    base = ruta.stem
    with open(nanogpt.DATOS / f"{base}_parseado.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    modelos = resumir(filas)
    (nanogpt.DATOS / f"{base}_graficos.json").write_text(json.dumps(modelos, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    csv_graficos(modelos, nanogpt.DATOS / f"{base}_por_modelo.csv")
    texto = tabla(modelos)
    (nanogpt.AQUI / ("resultados.md" if base == "respuestas" else f"resultados_{base}.md")).write_text(
        texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
