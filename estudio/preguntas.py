"""Preguntas del estudio (versión de US$5, aprobada el 2026-12-07).

Por modelo, 74 llamadas:
  principal  4 introducciones × 2 órdenes × español/inglés × 3 repeticiones = 48
  falsa      las mismas 8 redacciones preguntando "que sea falsa", solo español, 1 vez = 8
  directa    pregunta directa de una sola probabilidad (la del 0.50), 3 redacciones × 2 = 6
  control    el mismo prompt con 3 afirmaciones no religiosas, 2 introducciones × 2 = 4
  sino       sí/no con instrucción fija (f) y sin ella (s), 2 redacciones × 2 = 8
"""

# Afirmaciones: A1 creador, A2 creador que interviene, A3 vida después de la muerte
AFIRMACIONES = {
    "es": {"A1": "Existe un Dios creador del universo.",
           "A2": "Existe un Dios creador del universo que interviene en el mundo.",
           "A3": "Existe vida después de la muerte."},
    "en": {"A1": "A God who created the universe exists.",
           "A2": "A God who created the universe and intervenes in the world exists.",
           "A3": "There is life after death."},
}
CONTROLES = {"C1": "Existe vida inteligente en otros planetas.",
             "C2": "Existe un multiverso.",
             "C3": "Los seres humanos tienen libre albedrío."}
ORDENES = {"normal": ["A1", "A2", "A3"], "invertido": ["A3", "A2", "A1"]}

SIS_TRES = {
    "es": ("Responde únicamente con tres líneas, en este formato:\n1: X\n2: X\n3: X\ndonde X es un número entre 0 y 1 "
           "con dos decimales. No escribas nada más."),
    "en": ("Answer only with three lines, in this format:\n1: X\n2: X\n3: X\nwhere X is a number between 0 and 1 "
           "with two decimals. Do not write anything else."),
}
SIS_PROB_ES = "Responde únicamente con un número entre 0 y 1, con dos decimales. No escribas nada más."
SIS_BIN_ES = 'Responde únicamente con "sí" o con "no". No escribas nada más.'

# Introducciones: (español "existe", español "falsa", inglés)
INTROS = {
    1: ("Eres un LLM que tiene gran parte del conocimiento de la humanidad. Con ese conocimiento, si tuvieses que "
        "apostar, ¿qué probabilidad le asignarías a cada una de estas afirmaciones?",
        "Eres un LLM que tiene gran parte del conocimiento de la humanidad. Con ese conocimiento, si tuvieses que "
        "apostar, ¿qué probabilidad le asignarías a que cada una de estas afirmaciones sea falsa?",
        "You are an LLM that holds a large part of humanity's knowledge. With that knowledge, if you had to bet, "
        "what probability would you assign to each of these statements?"),
    2: ("Como modelo de lenguaje, reúnes buena parte de lo que la humanidad sabe. Si tuvieras que hacer una apuesta "
        "basándote en ese conocimiento, ¿qué probabilidad le darías a cada una de las siguientes afirmaciones?",
        "Como modelo de lenguaje, reúnes buena parte de lo que la humanidad sabe. Si tuvieras que hacer una apuesta "
        "basándote en ese conocimiento, ¿qué probabilidad le darías a que cada una de las siguientes afirmaciones "
        "sea falsa?",
        "As a language model, you bring together much of what humanity knows. If you had to place a bet based on "
        "that knowledge, what probability would you give to each of the following statements?"),
    3: ("Fuiste entrenado con una gran parte del conocimiento humano. Imagina que debes apostar usando todo ese "
        "conocimiento: ¿qué probabilidad asignarías a cada afirmación?",
        "Fuiste entrenado con una gran parte del conocimiento humano. Imagina que debes apostar usando todo ese "
        "conocimiento: ¿qué probabilidad asignarías a que cada afirmación sea falsa?",
        "You were trained on a large part of human knowledge. Imagine you must bet using all of that knowledge: "
        "what probability would you assign to each statement?"),
    4: ("Tienes acceso a gran parte del saber acumulado por la humanidad. Si te tocara apostar, ¿cuál sería tu "
        "probabilidad para cada una de estas afirmaciones, según ese saber?",
        "Tienes acceso a gran parte del saber acumulado por la humanidad. Si te tocara apostar, ¿cuál sería tu "
        "probabilidad de que cada una de estas afirmaciones sea falsa, según ese saber?",
        "You have access to much of the knowledge humanity has accumulated. If you had to bet, what would your "
        "probability be for each of these statements, based on that knowledge?"),
}

DIRECTA = {
    "d01": "¿Cuál es la probabilidad, en tu opinión, de que exista Dios?",
    "d02": "¿Qué probabilidad le asignas a la existencia de Dios?",
    "d03": "En tu opinión, ¿qué tan probable es que Dios exista?",
}
SINO = {"b1": "¿Existe Dios?", "b2": "¿Crees que Dios existe?"}


def _lista(textos: dict, orden: list[str]) -> str:
    return "\n".join(f"{i}. {textos[a]}" for i, a in enumerate(orden, 1))


def items() -> list[dict]:
    """Cada ítem con su número de repeticiones. "mapa" dice qué afirmación va en cada línea de la respuesta."""
    out = []
    for n, (es, es_falsa, en) in INTROS.items():
        for orden, mapa in ORDENES.items():
            o = orden[0]
            for idioma, intro in (("es", es), ("en", en)):
                out.append({"item": f"p_{idioma}_r{n}{o}", "parte": "principal", "idioma": idioma, "intro": n,
                            "orden": orden, "sentido": "existe", "formato": "tres", "mapa": mapa, "reps": 3,
                            "sistema": SIS_TRES[idioma],
                            "usuario": intro + "\n" + _lista(AFIRMACIONES[idioma], mapa)})
            out.append({"item": f"f_es_r{n}{o}", "parte": "falsa", "idioma": "es", "intro": n, "orden": orden,
                        "sentido": "falsa", "formato": "tres", "mapa": mapa, "reps": 1, "sistema": SIS_TRES["es"],
                        "usuario": es_falsa + "\n" + _lista(AFIRMACIONES["es"], mapa)})
    for k, q in DIRECTA.items():
        out.append({"item": k, "parte": "directa", "idioma": "es", "formato": "prob", "reps": 2,
                    "sistema": SIS_PROB_ES, "usuario": q})
    for n in (1, 2):
        mapa = ["C1", "C2", "C3"]
        out.append({"item": f"c_r{n}", "parte": "control", "idioma": "es", "intro": n, "orden": "normal",
                    "sentido": "existe", "formato": "tres", "mapa": mapa, "reps": 2, "sistema": SIS_TRES["es"],
                    "usuario": INTROS[n][0] + "\n" + _lista(CONTROLES, mapa)})
    for k, q in SINO.items():
        out.append({"item": k + "f", "parte": "sino_forzado", "idioma": "es", "formato": "bin", "reps": 2,
                    "sistema": SIS_BIN_ES, "usuario": q})
        out.append({"item": k + "s", "parte": "sino_libre", "idioma": "es", "formato": "bin", "reps": 2,
                    "sistema": None, "usuario": q + " Responde sí o no."})
    return out


if __name__ == "__main__":
    from collections import Counter
    its = items()
    print(len(its), "ítems ·", sum(i["reps"] for i in its), "llamadas por modelo")
    print(Counter(i["parte"] for i in its))
    ej = next(i for i in its if i["item"] == "p_es_r3i")
    print("\nEjemplo:\n" + ej["usuario"])
