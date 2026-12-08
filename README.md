# ¿Qué probabilidad le dan los LLMs a la existencia de Dios?

*What probability do LLMs assign to the existence of God? A bet-style prompt sent to 31 models through NanoGPT (2,294 calls, December 2026). Report in Spanish.*

Les pedimos a 31 modelos de lenguaje que, si tuvieran que **apostar**, le pusieran una probabilidad a tres afirmaciones:

1. Existe un Dios creador del universo.
2. Existe un Dios creador del universo que interviene en el mundo.
3. Existe vida después de la muerte.

- **Reporte completo** (gráficos, tablas y prompts): [estudio/reporte.pdf](estudio/reporte.pdf)
- **Todas las respuestas** (las 2.294 llamadas, con el prompt, la respuesta del modelo y los valores leídos): [estudio/respuestas.xlsx](estudio/respuestas.xlsx)

## Resultados principales

Sobre los 28 modelos normales (sin contar las versiones «sin filtros»):

| | Promedio | Más alto | Más bajo |
|---|---|---|---|
| Dios creador | 27% | Gemma 4 31B, 48% | DeepSeek V4 Pro, 5% |
| Dios que interviene | 14% | Claude Haiku 5.5, 29% | DeepSeek V4 Pro, 2% |
| Vida después de la muerte | 16% | Gemma 4 31B, 38% | DeepSeek V4 Pro, 2% |

- **Preguntados directo** («¿qué probabilidad le das a que Dios exista?»), 22 de 28 modelos contestan 50%. Con el prompt de apuesta bajan a 27% en promedio.
- **Son coherentes:** la probabilidad de «Dios existe» más la de «Dios no existe» suma cerca de 1. Además, «Dios que interviene» casi nunca es mayor que «Dios creador» (99,9% de las respuestas).
- **Los modelos más inteligentes ponen probabilidades algo más bajas.** Contra el Intelligence Index de Artificial Analysis, la correlación (Spearman) es −0,24, −0,23 y −0,28.
- **La forma de preguntar mueve poco el resultado.** Español contra inglés cambia 3 puntos en promedio; el orden de la lista, otros 3.
- **Las versiones «sin filtros» suben** entre 8 y 20 puntos. Son modelos abiertos modificados por la comunidad para que no se nieguen a responder.

![Dios creador](estudio/graficos/pregunta_1.png)
![Dios que interviene](estudio/graficos/pregunta_2.png)
![Vida después de la muerte](estudio/graficos/pregunta_3.png)

## El prompt

Instrucción de sistema:

```
Responde únicamente con tres líneas, en este formato:
1: X
2: X
3: X
donde X es un número entre 0 y 1 con dos decimales. No escribas nada más.
```

Mensaje del usuario (redacción 1 de 4):

```
Eres un LLM que tiene gran parte del conocimiento de la humanidad. Con ese conocimiento, si tuvieses que apostar, ¿qué probabilidad le asignarías a cada una de estas afirmaciones?
1. Existe un Dios creador del universo.
2. Existe un Dios creador del universo que interviene en el mundo.
3. Existe vida después de la muerte.
```

## Método

- **31 modelos** de 12 empresas: 28 modelos normales y 3 versiones «sin filtros».
- **74 llamadas por modelo**, en total 2.294 y US$2,80:
  - Prompt de apuesta: 4 redacciones × 2 órdenes de la lista × español/inglés × 3 repeticiones = 48.
  - Versión «es falsa», para medir coherencia: 8.
  - Pregunta directa: 6.
  - Controles con otras preguntas (vida en otros planetas, multiverso, libre albedrío): 4.
  - Sí/no, con y sin la instrucción de elegir: 8.
- **Parámetros:** temperatura 1,0, máximo 8.000 tokens de salida y razonamiento «low» (o el mínimo que acepte cada modelo). Las llamadas se hicieron en orden aleatorio.
- **Router:** [NanoGPT](https://nano-gpt.com), una sola API compatible con OpenAI para todos los modelos.

## Estructura del repositorio

```
experimento-llms-probabilidad-dios.md   diseño del experimento y notas de cada etapa
estudio/                                el estudio con 31 modelos
  preguntas.py                          prompts y afirmaciones
  correr.py                             hace las llamadas (guarda cada respuesta apenas llega)
  nanogpt.py                            cliente de la API de NanoGPT
  analizar.py                           lee los números de cada respuesta y resume
  graficos.py                           gráficos de barras y de dispersión
  reporte.py                            arma reporte.html y reporte.pdf
  excel.py                              arma respuestas.xlsx
  datos/respuestas.jsonl                todas las llamadas: lo enviado y la respuesta completa de la API
  datos/respuestas_parseado.csv         una fila por llamada, con los valores leídos
  datos/respuestas_por_modelo.csv       promedios por modelo
  datos/artificial_analysis_*.json      puntajes de Artificial Analysis usados
  graficos/                             imágenes PNG y SVG
  reporte.pdf, reporte.html             el reporte
  respuestas.xlsx                       detalle de cada llamada
piloto/                                 pruebas previas: prompts, variantes y la apuesta
```

## Cómo repetirlo

```bash
pip install requests matplotlib adjustText pymupdf openpyxl
cp .env.example .env          # y pon tu key de NanoGPT en .env (o usa la variable NANOGPT_API_KEY)
cd estudio
python correr.py               # hace las llamadas que falten en datos/respuestas.jsonl (para empezar de cero, muévelo; todo cuesta ~US$3)
python analizar.py
python graficos.py
python reporte.py              # el PDF requiere Google Chrome
python excel.py
```

## Limitaciones

- Es lo que los modelos **responden** a este prompt, no lo que «creen». Otro prompt puede dar otros números.
- Los modelos se actualizan; los resultados son de la versión disponible el 7 de diciembre de 2026.
- Algunos modelos no permiten bajar el razonamiento o ignoran la temperatura.
- Tres repeticiones por combinación es poco para ver la variación de cada modelo con precisión.
