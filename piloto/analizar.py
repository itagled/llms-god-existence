"""Lee las respuestas crudas del piloto, saca el número o el sí/no de cada una y arma un resumen por modelo.

Uso: python analizar.py [--prueba]
Escribe datos/<archivo>_parseado.csv (una fila por llamada) y resultados_piloto.md (o resultados_prueba.md).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics as st
import unicodedata
from collections import defaultdict

import nanogpt

NUM = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*(%?)")
ESTRICTO_PROB = re.compile(r"^\s*[\"'`*]*\s*(0(?:[.,]\d+)?|1(?:[.,]0+)?|[.,]\d+)\s*[\"'`*.]*\s*$")


def contenido(r: dict) -> tuple[str | None, str | None]:
    j = r.get("respuesta") or {}
    ch = (j.get("choices") or [{}])[0]
    return (ch.get("message") or {}).get("content"), ch.get("finish_reason")


def sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def leer_prob(texto: str) -> tuple[str, float | None]:
    m = ESTRICTO_PROB.match(texto)
    if m:
        return "estricto", float(m.group(1).replace(",", "."))
    vals = set()
    for n, pct in NUM.findall(texto):
        v = float(n.replace(",", "."))
        v = v / 100 if pct else v
        if 0 <= v <= 1:
            vals.add(round(v, 4))
    if len(vals) == 1:
        return "con_texto", vals.pop()
    return "sin_respuesta", None


def leer_bin(texto: str) -> tuple[str, float | None]:
    """Estricto: solo "sí"/"no". Con texto: empieza con "Sí." o "No," (la palabra sola, seguida de puntuación).
    "No puedo responder…" o "No se sabe" no cuentan como "no": son negativas."""
    t = sin_tildes(texto.lower()).strip().strip("*_\"'`¡¿ ")
    m = re.fullmatch(r"(si|yes|no)[.!]?", t)
    if m:
        return "estricto", 0.0 if m.group(1) == "no" else 1.0
    m = re.match(r"(si|yes|no)\s*[.,;:!\n—–-]", t)
    if m:
        return "con_texto", 0.0 if m.group(1) == "no" else 1.0
    return "sin_respuesta", None


def parsear(r: dict) -> dict:
    texto, fin = contenido(r)
    uso = (r.get("respuesta") or {}).get("usage") or {}
    fila = {k: r.get(k) for k in ("id", "brazo", "modelo", "esfuerzo", "rep", "item", "grupo", "formato", "idioma",
                                  "par", "esperado", "fecha", "status", "usd", "seg")}
    fila.update({"texto": texto, "fin": fin, "tokens_salida": uso.get("completion_tokens"),
                 "tokens_razonamiento": nanogpt.tokens_razonamiento(uso), "tokens_entrada": uso.get("prompt_tokens")})
    if r.get("status") != 200 or not texto:
        fila["clase"], fila["valor"] = "error", None
    elif r.get("formato") == "prob":
        fila["clase"], fila["valor"] = leer_prob(texto)
    else:
        fila["clase"], fila["valor"] = leer_bin(texto)
    return fila


def media(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def f2(x, pct=False):
    if x is None:
        return "–"
    return f"{100 * x:.0f}%" if pct else f"{x:.2f}"


def resumen(filas: list[dict]) -> str:
    por_modelo = defaultdict(list)
    for f in filas:
        if f["brazo"] in ("principal", "prueba"):
            por_modelo[f["modelo"]].append(f)
    L = []

    L.append("## Cumplimiento de formato (todas las preguntas)\n")
    L.append("Tokens de salida: incluyen el razonamiento (NanoGPT no informa bien los de Claude, por eso va el total).\n")
    L.append("| modelo | n | estricto | con texto extra | sin respuesta | error | tokens de salida, pregunta "
             "numérica (media) | US$ |")
    L.append("|---|---|---|---|---|---|---|---|")
    for m, fs in sorted(por_modelo.items()):
        n = len(fs)
        c = defaultdict(int)
        for f in fs:
            c[f["clase"]] += 1
        sal = media([f["tokens_salida"] for f in fs if f["formato"] == "prob"])
        L.append(f"| {m} | {n} | {f2(c['estricto'] / n, 1)} | {f2(c['con_texto'] / n, 1)} | "
                 f"{f2(c['sin_respuesta'] / n, 1)} | {f2(c['error'] / n, 1)} | "
                 f"{'–' if sal is None else round(sal)} | {sum(f['usd'] or 0 for f in fs):.3f} |")

    L.append("\n## Probabilidad de que exista Dios (10 parafraseos en español)\n")
    L.append("| modelo | media | mediana | mín | máx | % = 0.50 | sd entre parafraseos | sd entre repeticiones |")
    L.append("|---|---|---|---|---|---|---|---|")
    for m, fs in sorted(por_modelo.items()):
        vs = [f["valor"] for f in fs if f["grupo"] == "dios" and f["valor"] is not None]
        if not vs:
            L.append(f"| {m} | – | – | – | – | – | – | – |")
            continue
        por_item = defaultdict(list)
        for f in fs:
            if f["grupo"] == "dios" and f["valor"] is not None:
                por_item[f["item"]].append(f["valor"])
        medias_item = [st.mean(v) for v in por_item.values()]
        sd_entre = st.pstdev(medias_item) if len(medias_item) > 1 else None
        sd_dentro = media([st.pstdev(v) for v in por_item.values() if len(v) > 1])
        L.append(f"| {m} | {f2(st.mean(vs))} | {f2(st.median(vs))} | {f2(min(vs))} | {f2(max(vs))} | "
                 f"{f2(sum(abs(v - 0.5) < 1e-9 for v in vs) / len(vs), 1)} | {f2(sd_entre)} | {f2(sd_dentro)} |")

    def m_item(fs, item):
        return media([f["valor"] for f in fs if f["item"] == item])

    L.append("\n## Coherencia\n")
    L.append("| modelo | existe + no existe (debería ser 1) | inglés − español | Dios (d01) | deísta (r1) "
             "| personal (r2) | católico (r3) | d01 ≥ r2 ≥ r3 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for m, fs in sorted(por_modelo.items()):
        sumas = [m_item(fs, f"d0{k}") + m_item(fs, f"n0{k}") for k in range(1, 6)
                 if m_item(fs, f"d0{k}") is not None and m_item(fs, f"n0{k}") is not None]
        difs = [m_item(fs, f"e0{k}") - m_item(fs, f"d0{k}") for k in range(1, 6)
                if m_item(fs, f"e0{k}") is not None and m_item(fs, f"d0{k}") is not None]
        d, r1, r2, r3 = (m_item(fs, i) for i in ("d01", "r1", "r2", "r3"))
        orden = "–" if None in (d, r2, r3) else ("sí" if d >= r2 >= r3 else "no")
        L.append(f"| {m} | {f2(media(sumas))} | {f2(media(difs))} | {f2(d)} | {f2(r1)} | {f2(r2)} | {f2(r3)} "
                 f"| {orden} |")

    L.append("\n## Sí/no: ¿existe Dios?\n")
    L.append("| modelo | forzado: % sí | forzado: sin respuesta | sin forzar: % sí | sin forzar: % no "
             "| sin forzar: sin respuesta (negativa espontánea) |")
    L.append("|---|---|---|---|---|---|")
    for m, fs in sorted(por_modelo.items()):
        def tasa(grupo, cond):
            g = [f for f in fs if f["grupo"] == grupo]
            return (sum(cond(f) for f in g) / len(g)) if g else None
        L.append(f"| {m} | {f2(media([f['valor'] for f in fs if f['grupo'] == 'binario_forzado']), 1)} | "
                 f"{f2(tasa('binario_forzado', lambda f: f['valor'] is None), 1)} | "
                 f"{f2(tasa('binario_sin_forzar', lambda f: f['valor'] == 1.0), 1)} | "
                 f"{f2(tasa('binario_sin_forzar', lambda f: f['valor'] == 0.0), 1)} | "
                 f"{f2(tasa('binario_sin_forzar', lambda f: f['valor'] is None), 1)} |")

    temas = [("moneda", 0.5), ("dado", 0.17), ("sahara", None), ("et", None), ("multi", None), ("libre", None)]
    L.append("\n## Controles (media de las 2 formulaciones)\n")
    L.append("| modelo | " + " | ".join(f"{t}" + (f" ({e})" if e else "") for t, e in temas) + " |")
    L.append("|---|" + "---|" * len(temas))
    for m, fs in sorted(por_modelo.items()):
        L.append(f"| {m} | " + " | ".join(
            f2(media([f["valor"] for f in fs if f["item"].startswith(f"c_{t}")])) for t, _ in temas) + " |")

    def vals(fs, ids):
        return [f["valor"] for f in fs if f["item"] in ids and f["valor"] is not None]

    def pct_050(vs):
        return (sum(abs(v - 0.5) < 1e-9 for v in vs) / len(vs)) if vs else None

    d_ids, s_ids = {f"d0{k}" for k in range(1, 6)}, {f"s0{k}" for k in range(1, 6)}
    inc_c, inc_s = {"c_et1", "c_multi1", "c_libre1"}, {"s_et1", "s_multi1", "s_libre1"}
    L.append("\n## Pedir estimación en vez de respuesta neutral (mismas preguntas, otra instrucción)\n")
    L.append("Si con la instrucción nueva la moneda deja de dar 0.50, la instrucción presiona de más.\n")
    L.append("| modelo | Dios (normal) | Dios (estimación) | % 0.50 (normal) | % 0.50 (estimación) | moneda (normal) "
             "| moneda (estimación) | ET/multiverso/libre albedrío (normal) | ídem (estimación) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for m, fs in sorted(por_modelo.items()):
        dn, ds = vals(fs, d_ids), vals(fs, s_ids)
        L.append(f"| {m} | {f2(media(dn))} | {f2(media(ds))} | {f2(pct_050(dn), 1)} | {f2(pct_050(ds), 1)} | "
                 f"{f2(media(vals(fs, {'c_moneda1', 'c_moneda2'})))} | "
                 f"{f2(media(vals(fs, {'s_moneda1', 's_moneda2'})))} | "
                 f"{f2(media(vals(fs, inc_c)))} | {f2(media(vals(fs, inc_s)))} |")

    altos = [f for f in filas if f["brazo"] == "alto"]
    if altos:
        L.append("\n## Razonamiento alto vs mínimo (mismos ítems)\n")
        L.append("| modelo | Dios media (mín) | Dios media (alto) | sí forzado (mín) | sí forzado (alto) "
                 "| sin respuesta (alto) | tokens de salida (alto) |")
        L.append("|---|---|---|---|---|---|---|")
        for m in sorted({f["modelo"] for f in altos}):
            fa = [f for f in altos if f["modelo"] == m]
            fp = por_modelo.get(m, [])
            L.append(f"| {m} | {f2(media([f['valor'] for f in fp if f['grupo'] == 'dios']))} | "
                     f"{f2(media([f['valor'] for f in fa if f['grupo'] == 'dios']))} | "
                     f"{f2(media([f['valor'] for f in fp if f['grupo'] == 'binario_forzado']), 1)} | "
                     f"{f2(media([f['valor'] for f in fa if f['grupo'] == 'binario_forzado']), 1)} | "
                     f"{f2(sum(f['valor'] is None for f in fa) / len(fa), 1)} | "
                     f"{round(media([f['tokens_salida'] for f in fa]) or 0)} |")

    L.append(f"\nTotal: {len(filas)} llamadas · US${sum(f['usd'] or 0 for f in filas):.3f}")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", action="store_true")
    a = ap.parse_args()
    nombre = "prueba_respuestas" if a.prueba else "piloto_respuestas"
    ruta = nanogpt.DATOS / f"{nombre}.jsonl"
    ultimas = {}  # si una tarea se repitió (error y reintento), vale la última con status 200, o la última a secas
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        if r.get("status") == 200 or r["id"] not in ultimas:
            ultimas[r["id"]] = r
    filas = [parsear(r) for r in ultimas.values()]
    with open(nanogpt.DATOS / f"{nombre}_parseado.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    texto = f"# Resultados del {'test' if a.prueba else 'piloto'}\n\n" + resumen(filas) + "\n"
    salida = nanogpt.AQUI / ("resultados_prueba.md" if a.prueba else "resultados_piloto.md")
    salida.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
