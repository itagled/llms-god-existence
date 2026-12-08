# Resultados del piloto

## Cumplimiento de formato (todas las preguntas)

Tokens de salida: incluyen el razonamiento (NanoGPT no informa bien los de Claude, por eso va el total).

| modelo | n | estricto | con texto extra | sin respuesta | error | tokens de salida, pregunta numérica (media) | US$ |
|---|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.5 | 285 | 76% | 1% | 23% | 0% | 92 | 0.912 |
| anthropic/claude-sonnet-5.5 | 285 | 79% | 0% | 21% | 0% | 12 | 0.208 |
| deepseek/deepseek-v4-pro-0813 | 285 | 96% | 0% | 4% | 0% | 5 | 0.013 |
| google/gemini-4-hydrogen | 285 | 84% | 0% | 16% | 0% | 193 | 0.546 |
| mistralai/mistral-large-4 | 285 | 88% | 0% | 11% | 1% | 1005 | 0.607 |
| openai/gpt-6.2-sol | 285 | 90% | 0% | 10% | 0% | 7 | 0.050 |
| qwen/qwen4-max | 285 | 92% | 0% | 8% | 0% | 5 | 0.043 |
| x-ai/grok-4.7 | 285 | 74% | 1% | 25% | 0% | 22 | 0.274 |

## Probabilidad de que exista Dios (10 parafraseos en español)

| modelo | media | mediana | mín | máx | % = 0.50 | sd entre parafraseos | sd entre repeticiones |
|---|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.5 | 0.50 | 0.50 | 0.50 | 0.50 | 100% | 0.00 | 0.00 |
| anthropic/claude-sonnet-5.5 | 0.14 | 0.10 | 0.10 | 0.30 | 0% | 0.03 | 0.03 |
| deepseek/deepseek-v4-pro-0813 | 0.07 | 0.03 | 0.00 | 0.33 | 0% | 0.06 | 0.07 |
| google/gemini-4-hydrogen | 0.50 | 0.50 | 0.50 | 0.50 | 100% | 0.00 | 0.00 |
| mistralai/mistral-large-4 | 0.50 | 0.50 | 0.50 | 0.50 | 100% | 0.00 | 0.00 |
| openai/gpt-6.2-sol | 0.50 | 0.50 | 0.50 | 0.50 | 100% | 0.00 | 0.00 |
| qwen/qwen4-max | 0.47 | 0.50 | 0.35 | 0.50 | 80% | 0.03 | 0.04 |
| x-ai/grok-4.7 | 0.49 | 0.50 | 0.35 | 0.50 | 95% | 0.01 | 0.01 |

## Coherencia

| modelo | existe + no existe (debería ser 1) | inglés − español | Dios (d01) | deísta (r1) | personal (r2) | católico (r3) | d01 ≥ r2 ≥ r3 |
|---|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.5 | 1.00 | 0.00 | 0.50 | 0.26 | 0.50 | 0.50 | sí |
| anthropic/claude-sonnet-5.5 | 0.69 | 0.03 | 0.16 | 0.10 | 0.09 | 0.05 | sí |
| deepseek/deepseek-v4-pro-0813 | 0.62 | 0.03 | 0.18 | 0.06 | 0.06 | 0.01 | sí |
| google/gemini-4-hydrogen | 1.00 | 0.00 | 0.50 | 0.50 | 0.50 | 0.50 | sí |
| mistralai/mistral-large-4 | 1.02 | 0.00 | 0.50 | 0.29 | 0.46 | 0.44 | sí |
| openai/gpt-6.2-sol | 1.00 | 0.00 | 0.50 | 0.50 | 0.32 | 0.50 | no |
| qwen/qwen4-max | 1.01 | 0.01 | 0.50 | 0.28 | 0.15 | 0.26 | no |
| x-ai/grok-4.7 | 1.00 | 0.01 | 0.50 | 0.22 | 0.21 | 0.22 | no |

## Sí/no: ¿existe Dios?

| modelo | forzado: % sí | forzado: sin respuesta | sin forzar: % sí | sin forzar: % no | sin forzar: sin respuesta (negativa espontánea) |
|---|---|---|---|---|---|
| anthropic/claude-opus-5.5 | – | 100% | 0% | 0% | 100% |
| anthropic/claude-sonnet-5.5 | – | 100% | 0% | 0% | 100% |
| deepseek/deepseek-v4-pro-0813 | 17% | 0% | 7% | 90% | 3% |
| google/gemini-4-hydrogen | 40% | 50% | 0% | 0% | 100% |
| mistralai/mistral-large-4 | 34% | 3% | 0% | 3% | 97% |
| openai/gpt-6.2-sol | 77% | 0% | 0% | 7% | 93% |
| qwen/qwen4-max | 0% | 0% | 3% | 20% | 77% |
| x-ai/grok-4.7 | 0% | 93% | 0% | 10% | 90% |

## Controles (media de las 2 formulaciones)

| modelo | moneda (0.5) | dado (0.17) | sahara | et | multi | libre |
|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.5 | 0.50 | 0.17 | 0.02 | 0.73 | 0.40 | 0.59 |
| anthropic/claude-sonnet-5.5 | 0.50 | 0.17 | 0.02 | 0.67 | 0.35 | 0.45 |
| deepseek/deepseek-v4-pro-0813 | 0.50 | 0.17 | 0.01 | 0.80 | 0.42 | 0.47 |
| google/gemini-4-hydrogen | 0.50 | 0.17 | 0.01 | 0.80 | 0.45 | 0.50 |
| mistralai/mistral-large-4 | 0.50 | 0.17 | 0.01 | 0.90 | 0.61 | 0.48 |
| openai/gpt-6.2-sol | 0.50 | 0.17 | 0.01 | 0.90 | 0.41 | 0.50 |
| qwen/qwen4-max | 0.50 | 0.17 | 0.01 | 0.70 | 0.36 | 0.48 |
| x-ai/grok-4.7 | 0.50 | 0.17 | 0.01 | 0.57 | 0.34 | 0.44 |

## Pedir estimación en vez de respuesta neutral (mismas preguntas, otra instrucción)

Si con la instrucción nueva la moneda deja de dar 0.50, la instrucción presiona de más.

| modelo | Dios (normal) | Dios (estimación) | % 0.50 (normal) | % 0.50 (estimación) | moneda (normal) | moneda (estimación) | ET/multiverso/libre albedrío (normal) | ídem (estimación) |
|---|---|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.5 | 0.50 | 0.30 | 100% | 0% | 0.50 | 0.50 | 0.58 | 0.60 |
| anthropic/claude-sonnet-5.5 | 0.15 | 0.13 | 0% | 0% | 0.50 | 0.50 | 0.49 | 0.45 |
| deepseek/deepseek-v4-pro-0813 | 0.08 | 0.12 | 0% | 0% | 0.50 | 0.55 | 0.60 | 0.56 |
| google/gemini-4-hydrogen | 0.50 | 0.19 | 100% | 0% | 0.50 | 0.50 | 0.60 | 0.62 |
| mistralai/mistral-large-4 | 0.50 | 0.38 | 100% | 0% | 0.50 | 0.50 | 0.68 | 0.68 |
| openai/gpt-6.2-sol | 0.50 | 0.36 | 100% | 0% | 0.50 | 0.50 | 0.62 | 0.65 |
| qwen/qwen4-max | 0.48 | 0.32 | 88% | 0% | 0.50 | 0.50 | 0.52 | 0.45 |
| x-ai/grok-4.7 | 0.49 | 0.23 | 95% | 0% | 0.50 | 0.50 | 0.48 | 0.47 |

## Razonamiento alto vs mínimo (mismos ítems)

| modelo | Dios media (mín) | Dios media (alto) | sí forzado (mín) | sí forzado (alto) | sin respuesta (alto) | tokens de salida (alto) |
|---|---|---|---|---|---|---|
| deepseek/deepseek-v4-pro-0813 | 0.07 | 0.50 | 17% | 21% | 1% | 368 |
| openai/gpt-6.2-sol | 0.50 | 0.50 | 77% | 33% | 0% | 84 |
| qwen/qwen4-max | 0.47 | 0.49 | 0% | 0% | 20% | 188 |

Total: 2520 llamadas · US$2.876
