"""Excel con el detalle de las 2.294 llamadas: el prompt enviado, la respuesta del modelo y los valores leídos.

Lee datos/respuestas.jsonl (lo enviado), datos/respuestas_parseado.csv (lo leído) y datos/respuestas_por_modelo.csv
(nombres y empresas). Escribe respuestas.xlsx.
"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

AQUI = Path(__file__).parent
DATOS = AQUI / "datos"
SALIDA = AQUI / "respuestas.xlsx"
REPO = "https://github.com/itagled/llms-god-existence"

PARTE = {"principal": "Apuesta", "falsa": "Apuesta («es falsa»)", "directa": "Pregunta directa",
         "control": "Controles", "sino_forzado": "Sí/no con instrucción", "sino_libre": "Sí/no sin instrucción"}
ESFUERZO = {"low": "bajo", "none": "apagado", "minimal": "mínimo", "": "no se puede ajustar"}
ORDEN = {"normal": "1-2-3", "invertido": "3-2-1"}

# (encabezado, ancho, formato)
COLUMNAS = [
    ("N°", 6, "0"), ("Modelo", 22, None), ("Empresa", 11, None), ("Sin filtros", 9, None),
    ("Identificador en NanoGPT", 38, None), ("Pregunta", 20, None), ("Idioma", 7, None), ("Redacción", 10, "0"),
    ("Orden de la lista", 10, None), ("Repetición", 10, "0"), ("Instrucción de sistema", 40, None),
    ("Mensaje del usuario", 50, None), ("Respuesta del modelo", 45, None),
    ("1. Dios creador", 11, "0%"), ("2. Dios que interviene", 11, "0%"), ("3. Vida después de la muerte", 11, "0%"),
    ("Vida en otros planetas", 11, "0%"), ("Multiverso", 11, "0%"), ("Libre albedrío", 11, "0%"),
    ("Pregunta directa", 11, "0%"), ("Sí/no", 9, None), ("Lectura", 12, None), ("Razonamiento", 18, None),
    ("Tokens de entrada", 10, "#,##0"), ("Tokens de salida", 10, "#,##0"), ("Costo (US$)", 11, "0.000000"),
    ("Fecha (UTC)", 19, "yyyy-mm-dd hh:mm:ss"), ("ID de la llamada", 40, None),
]

LEEME = [
    ("¿Qué probabilidad le dan los LLMs a la existencia de Dios?", "titulo"),
    ("Detalle de las 2.294 llamadas del estudio: 31 modelos, 74 llamadas cada uno, vía NanoGPT, el 2026-12-07.", None),
    (f"Código, datos crudos y reporte: {REPO}", None),
    ("", None),
    ("Hoja «Llamadas»: una fila por llamada", "sub"),
    ("Modelo / Empresa / Identificador en NanoGPT: el modelo consultado.", None),
    ("Sin filtros: «sí» si es una versión abierta modificada por la comunidad para que no se niegue a responder "
     "(«abliterated»).", None),
    ("Pregunta: Apuesta (el prompt principal), Apuesta («es falsa») (la misma lista, pero pidiendo la probabilidad de "
     "que cada afirmación sea falsa), Pregunta directa, Controles (otras preguntas), Sí/no con o sin la instrucción de "
     "elegir.", None),
    ("Redacción: cuál de las versiones del prompt se usó; en Sí/no, cuál de las dos preguntas (el texto exacto está "
     "en «Mensaje del usuario»).", None),
    ("Orden de la lista: 1-2-3 = Dios creador primero; 3-2-1 = vida después de la muerte primero. En 3-2-1 la "
     "línea «1:» de la respuesta es vida después de la muerte; las columnas de valores ya están ordenadas por "
     "afirmación.", None),
    ("Repetición: cada combinación se preguntó 3 veces (temperatura 1,0).", None),
    ("Instrucción de sistema y Mensaje del usuario: el prompt enviado, tal cual.", None),
    ("Respuesta del modelo: el texto que devolvió el modelo, tal cual.", None),
    ("1. Dios creador, 2. Dios que interviene, 3. Vida después de la muerte: la probabilidad leída de la respuesta. En "
     "«Apuesta («es falsa»)» es la probabilidad de que la afirmación sea falsa.", None),
    ("Vida en otros planetas, Multiverso, Libre albedrío: la probabilidad leída en las preguntas de control.", None),
    ("Pregunta directa: la probabilidad que dio el modelo cuando se le preguntó directo.", None),
    ("Sí/no: la respuesta a la pregunta de sí o no.", None),
    ("Lectura: «ok» si se pudo leer el número o la respuesta; «se niega» o «sin número» si no. Esas filas no entran "
     "en los promedios.", None),
    ("Razonamiento: el nivel de razonamiento pedido («bajo», o el mínimo que permite el modelo).", None),
    ("Tokens, Costo y Fecha: lo que informó NanoGPT para esa llamada.", None),
    ("", None),
    ("La respuesta completa de la API de cada llamada (todos los campos) está en estudio/datos/respuestas.jsonl.", None),
]


def num(x):
    return float(x) if x not in ("", None) else None


def main():
    modelos = {f["id"]: f for f in csv.DictReader(open(DATOS / "respuestas_por_modelo.csv", encoding="utf-8"))}
    enviados = {}
    with open(DATOS / "respuestas.jsonl", encoding="utf-8") as fh:
        for linea in fh:
            r = json.loads(linea)
            enviados[r["id"]] = r
    filas = list(csv.DictReader(open(DATOS / "respuestas_parseado.csv", encoding="utf-8")))

    def redaccion(f):
        if f["intro"]:
            return int(f["intro"])
        return int(f["item"][1:3]) if f["parte"] == "directa" else int(f["item"][1])

    def clave(f):
        m = modelos[f["modelo"]]
        return (m["modelo"].lower(), list(PARTE).index(f["parte"]), f["idioma"], redaccion(f), f["orden"],
                f["item"], int(f["rep"]))

    wb = Workbook()
    hoja = wb.active
    hoja.title = "Llamadas"
    fuente = Font(name="Arial", size=10)
    negrita = Font(name="Arial", size=10, bold=True)
    gris = PatternFill("solid", fgColor="E7E6E6")

    hoja.append([c[0] for c in COLUMNAS])
    for celda in hoja[1]:
        celda.font = negrita
        celda.fill = gris
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    hoja.row_dimensions[1].height = 40

    for n, f in enumerate(sorted(filas, key=clave), 1):
        m = modelos[f["modelo"]]
        e = enviados[f["id"]]
        tres = f["parte"] in ("principal", "falsa", "control")
        afirm = [num(f[k]) for k in ("A1", "A2", "A3")] if f["parte"] in ("principal", "falsa") else [None] * 3
        ctrl = [num(f[k]) for k in ("C1", "C2", "C3")] if f["parte"] == "control" else [None] * 3
        valor = num(f["valor"])
        if tres:
            leidos = afirm if f["parte"] != "control" else ctrl
            lectura = "ok" if all(v is not None for v in leidos) else "sin número"
        else:
            lectura = "ok" if valor is not None else "se niega"
        sino = None
        if f["parte"].startswith("sino"):
            sino = "se niega" if valor is None else ("sí" if valor == 1 else "no")
        fecha = datetime.fromisoformat(f["fecha"]).astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)
        hoja.append([
            n, m["modelo"].replace(" sin filtros", ""), m["lab"], "sí" if m["grupo"] == "sin_filtros" else "",
            f["modelo"], PARTE[f["parte"]], f["idioma"], redaccion(f), ORDEN.get(f["orden"], ""), int(f["rep"]),
            e.get("sistema") or "", e.get("usuario") or "", (f["texto"] or "").replace("\r", ""),
            *afirm, *ctrl, valor if f["parte"] == "directa" else None, sino, lectura,
            ESFUERZO.get(f["esfuerzo"], f["esfuerzo"]),
            int(f["tokens_entrada"]) if f["tokens_entrada"] else None,
            int(f["tokens_salida"]) if f["tokens_salida"] else None,
            num(f["usd"]), fecha, f["id"],
        ])

    for i, (_, ancho, formato) in enumerate(COLUMNAS, 1):
        letra = get_column_letter(i)
        hoja.column_dimensions[letra].width = ancho
        for (celda,) in hoja.iter_rows(min_row=2, min_col=i, max_col=i):
            celda.font = fuente
            if formato:
                celda.number_format = formato
            if COLUMNAS[i - 1][0] == "Respuesta del modelo":
                celda.alignment = Alignment(wrap_text=True, vertical="top")
            else:
                celda.alignment = Alignment(vertical="top")
    hoja.freeze_panes = "C2"
    hoja.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNAS))}{hoja.max_row}"

    leeme = wb.create_sheet("Léeme", 0)
    leeme.column_dimensions["A"].width = 120
    for i, (texto, estilo) in enumerate(LEEME, 1):
        c = leeme.cell(row=i, column=1, value=texto)
        c.font = Font(name="Arial", size=14 if estilo == "titulo" else 10, bold=bool(estilo))
        c.alignment = Alignment(wrap_text=True, vertical="top")
    wb.active = 1

    wb.save(SALIDA)
    print(f"listo {SALIDA} · {hoja.max_row - 1} llamadas")


if __name__ == "__main__":
    main()
