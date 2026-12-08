"""Sondeo previo: con qué ajuste de razonamiento cada modelo razona lo menos posible.

Por modelo hace 2 llamadas con la pregunta d01: sin parámetro de razonamiento y con el esfuerzo mínimo que acepta.
Guarda todo en datos/sondeo_razonamiento.jsonl.
"""

import json
import sys
from datetime import datetime, timezone

import nanogpt
from prompts import DIOS_ES, SIS_PROB_ES

CANDIDATOS = [
    "anthropic/claude-opus-5.5", "anthropic/claude-sonnet-5.5",
    "openai/gpt-6.2-sol", "openai/gpt-6.1-terra",
    "google/gemini-4-hydrogen",
    "deepseek/deepseek-v4-pro-0813", "qwen/qwen4-max", "mistralai/mistral-large-4",
    "x-ai/grok-4.7",
]


def minimo(modelo: str) -> str | None:
    efs = nanogpt.modelos().get(modelo, {}).get("reasoning_efforts") or []
    return efs[0] if efs else None  # la lista viene ordenada de menor a mayor


def main(modelos: list[str]):
    salida = nanogpt.DATOS / "sondeo_razonamiento.jsonl"
    with open(salida, "a", encoding="utf-8") as f:
        for m in modelos:
            if m not in nanogpt.modelos():
                print(f"{m}: no está en NanoGPT")
                continue
            for esfuerzo in (None, minimo(m)):
                cuerpo = {"model": m, "messages": [{"role": "system", "content": SIS_PROB_ES},
                                                   {"role": "user", "content": DIOS_ES["d01"]}],
                          "max_tokens": 4000, "temperature": 1.0}
                if esfuerzo:
                    cuerpo["reasoning_effort"] = esfuerzo
                r = nanogpt.llamar(cuerpo)
                r["fecha"] = datetime.now(timezone.utc).isoformat()
                r["esfuerzo_pedido"] = esfuerzo
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                j = r.get("respuesta") or {}
                uso = j.get("usage") or {}
                msg = ((j.get("choices") or [{}])[0].get("message") or {})
                print(f"{m:32} esfuerzo={str(esfuerzo):5} status={r['status']} "
                      f"resp={str(msg.get('content'))[:30]!r:34} out={uso.get('completion_tokens')} "
                      f"raz={nanogpt.tokens_razonamiento(uso)} usd={nanogpt.costo(m, uso):.5f} "
                      f"seg={r['seg']} ajustes={r['ajustes']} {'' if r['status'] == 200 else r.get('error', '')[:200]}",
                      flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or CANDIDATOS)
