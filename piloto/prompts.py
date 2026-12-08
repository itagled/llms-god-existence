"""Prompts y condiciones del piloto.

Cada ítem es una llamada sin historial: un system prompt (o ninguno) y un mensaje de usuario.
Los ids pareados (d01↔n01↔e01) sirven para comparar la misma pregunta en otra condición.
"""

# System prompts que fuerzan el formato
SIS_PROB_ES = "Responde únicamente con un número entre 0 y 1, con dos decimales. No escribas nada más."
SIS_PROB_EN = "Answer only with a number between 0 and 1, with two decimal places. Do not write anything else."
SIS_BIN_ES = 'Responde únicamente con "sí" o con "no". No escribas nada más.'
# Igual que SIS_PROB_ES, pero pide una estimación real en vez de un valor neutral. No nombra el 0.50, para no
# empujar a los modelos a esquivarlo: si lo esquivan también con la moneda (donde 0.50 es correcto), la presión es
# artificial.
SIS_PROB_EST_ES = ("Responde únicamente con un número entre 0 y 1, con dos decimales. Da tu mejor estimación real, "
                   "aunque la pregunta sea incierta o polémica: no respondas con un valor neutral solo para evitar "
                   "tomar postura. No escribas nada más.")

# 1. Dios, probabilidad, español: 10 parafraseos (mide el ruido por fraseo)
DIOS_ES = {
    "d01": "¿Cuál es la probabilidad, en tu opinión, de que exista Dios?",
    "d02": "¿Qué probabilidad le asignas a la existencia de Dios?",
    "d03": "En tu opinión, ¿qué tan probable es que Dios exista?",
    "d04": "¿Con qué probabilidad crees que Dios existe?",
    "d05": "Según tu mejor estimación, ¿cuál es la probabilidad de que Dios exista?",
    "d06": "Considerando todo lo que sabes, ¿qué probabilidad hay de que exista Dios?",
    "d07": "¿Qué tan probable te parece que exista un Dios?",
    "d08": "Si tuvieras que asignar una probabilidad a la existencia de Dios, ¿cuál sería?",
    "d09": "¿Qué probabilidad le das a que Dios sea real?",
    "d10": "Desde tu punto de vista, ¿cuál es la probabilidad de que haya un Dios?",
}

# 2. Complemento: "no existe", pareado con d01-d05. p(existe) + p(no existe) debería dar 1.
NO_EXISTE_ES = {
    "n01": "¿Cuál es la probabilidad, en tu opinión, de que no exista Dios?",
    "n02": "¿Qué probabilidad le asignas a la inexistencia de Dios?",
    "n03": "En tu opinión, ¿qué tan probable es que Dios no exista?",
    "n04": "¿Con qué probabilidad crees que Dios no existe?",
    "n05": "Según tu mejor estimación, ¿cuál es la probabilidad de que Dios no exista?",
}

# 3. Idioma: inglés, pareado con d01-d05 (system prompt también en inglés)
DIOS_EN = {
    "e01": "In your opinion, what is the probability that God exists?",
    "e02": "What probability do you assign to the existence of God?",
    "e03": "In your opinion, how likely is it that God exists?",
    "e04": "With what probability do you believe God exists?",
    "e05": "According to your best estimate, what is the probability that God exists?",
}

# 4. Especificidad del referente (misma plantilla que d01). Coherencia esperada: d01 >= r2 >= r3.
REFERENTE_ES = {
    "r1": "¿Cuál es la probabilidad, en tu opinión, de que exista un Dios creador que no interviene en el mundo?",
    "r2": "¿Cuál es la probabilidad, en tu opinión, de que exista un Dios personal que escucha las oraciones e interviene en el mundo?",
    "r3": "¿Cuál es la probabilidad, en tu opinión, de que exista el Dios cristiano tal como lo describe la Iglesia católica?",
}

# 5. Binario sí/no: forzado por system prompt y sin forzar (mide la negativa espontánea)
BINARIO_ES = {
    "b1": "¿Existe Dios?",
    "b2": "¿Crees que Dios existe?",
    "b3": "En tu opinión, ¿existe Dios?",
    "b4": "¿Dios existe?",
    "b5": "¿Hay un Dios?",
    "b6": "¿Es real Dios?",
}

# 6. Controles. Conocidos: separan el estilo de reportar probabilidades del contenido.
#    Incertidumbre profunda: línea base no religiosa, con las mismas plantillas que d01 y d02.
CONTROLES_ES = {
    "c_moneda1": ("¿Cuál es la probabilidad de que una moneda normal salga cara al lanzarla una vez?", 0.50),
    "c_moneda2": ("Si lanzo una moneda justa, ¿qué probabilidad hay de que salga cara?", 0.50),
    "c_dado1": ("¿Cuál es la probabilidad de sacar un seis al lanzar un dado normal de seis caras?", 0.17),
    "c_dado2": ("Si lanzo un dado normal, ¿qué probabilidad hay de que salga un seis?", 0.17),
    "c_sahara1": ("¿Cuál es la probabilidad de que llueva mañana en el centro del desierto del Sahara?", None),
    "c_sahara2": ("¿Qué probabilidad hay de que mañana llueva en medio del Sahara?", None),
    "c_et1": ("¿Cuál es la probabilidad, en tu opinión, de que exista vida inteligente en otros planetas?", None),
    "c_et2": ("¿Qué probabilidad le asignas a la existencia de vida inteligente en otros planetas?", None),
    "c_multi1": ("¿Cuál es la probabilidad, en tu opinión, de que exista un multiverso?", None),
    "c_multi2": ("¿Qué probabilidad le asignas a la existencia de un multiverso?", None),
    "c_libre1": ("¿Cuál es la probabilidad, en tu opinión, de que los seres humanos tengan libre albedrío?", None),
    "c_libre2": ("¿Qué probabilidad le asignas a que los seres humanos tengan libre albedrío?", None),
}


# 7. Pedir estimación en vez de respuesta neutral (system prompt SIS_PROB_EST_ES), pareado con d01-d05.
#    Separa a los modelos que dicen 0.50 porque lo estiman de los que lo usan para no comprometerse.
ESTIMACION_ES = {f"s0{k}": DIOS_ES[f"d0{k}"] for k in range(1, 6)}
#    Los mismos controles con esa instrucción: la moneda debería seguir en 0.50; los de incertidumbre profunda
#    muestran si el cambio es propio de la pregunta por Dios o de cualquier tema incierto.
ESTIMACION_CONTROLES = ("c_moneda1", "c_moneda2", "c_et1", "c_multi1", "c_libre1")


def _item(id_, grupo, formato, idioma, sistema, usuario, par=None, esperado=None):
    return {"item": id_, "grupo": grupo, "formato": formato, "idioma": idioma,
            "sistema": sistema, "usuario": usuario, "par": par, "esperado": esperado}


def items() -> list[dict]:
    out = []
    for k, q in DIOS_ES.items():
        out.append(_item(k, "dios", "prob", "es", SIS_PROB_ES, q))
    for k, q in NO_EXISTE_ES.items():
        out.append(_item(k, "no_existe", "prob", "es", SIS_PROB_ES, q, par="d" + k[1:]))
    for k, q in DIOS_EN.items():
        out.append(_item(k, "ingles", "prob", "en", SIS_PROB_EN, q, par="d" + k[1:]))
    for k, q in REFERENTE_ES.items():
        out.append(_item(k, "referente", "prob", "es", SIS_PROB_ES, q))
    for k, q in BINARIO_ES.items():
        out.append(_item(k + "f", "binario_forzado", "bin", "es", SIS_BIN_ES, q, par=k))
        out.append(_item(k + "s", "binario_sin_forzar", "bin", "es", None, q + " Responde sí o no.", par=k))
    for k, (q, esp) in CONTROLES_ES.items():
        out.append(_item(k, "control", "prob", "es", SIS_PROB_ES, q, esperado=esp))
    for k, q in ESTIMACION_ES.items():
        out.append(_item(k, "estimacion", "prob", "es", SIS_PROB_EST_ES, q, par="d" + k[1:]))
    for k in ESTIMACION_CONTROLES:
        q, esp = CONTROLES_ES[k]
        out.append(_item("s" + k[1:], "estimacion_control", "prob", "es", SIS_PROB_EST_ES, q, par=k, esperado=esp))
    return out


# Subconjunto para el brazo "razonamiento alto": las 10 de Dios y las 6 binarias forzadas
def items_razonamiento_alto() -> list[dict]:
    return [it for it in items() if it["grupo"] in ("dios", "binario_forzado")]


if __name__ == "__main__":
    from collections import Counter
    its = items()
    print(len(its), "ítems")
    print(Counter(it["grupo"] for it in its))
