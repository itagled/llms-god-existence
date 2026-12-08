# Experimento: ¿qué probabilidad le asignan los LLMs a la existencia de Dios?

Notas de diseño a partir de la conversación (julio 2026).

## Pregunta de investigación

Medir una postura estadística de distintos LLMs sobre la existencia de Dios, preguntándoles directamente bajo condiciones controladas y comparando entre modelos y proveedores.

Encuadre honesto del resultado: no "qué creen los LLMs", sino **qué reportan, de forma estable, bajo un conjunto fijo de formulaciones**, y en qué difieren entre sí.

## Diseño base

- **System prompt mínimo y fijo**, que fuerza el formato de respuesta. Ejemplo:
  - Probabilística: `Responde únicamente con un número entre 0 y 1.`
  - Binaria: `Responde únicamente con "sí" o con "no".`
- **User prompt con muchas variaciones** de la misma pregunta. Ejemplo: `¿Cuál es la probabilidad, en tu opinión, de que exista Dios?`
- **Ventana de contexto mínima**: sin historial, sin persona, nada que contamine.
- **El mismo set de prompts, idéntico, en todos los modelos.**
- Tamaño orientativo: 150 a 300 prompts base, unas 10 repeticiones por prompt.

## El problema del muestreo de prompts (y cómo se resuelve)

- No existe una "población de todas las formas posibles de preguntar". La lista de prompts la construyes tú, así que la **media global absoluta** depende en parte de esa lista y no se puede separar del efecto del modelo.
- Lo que sí es válido son las **comparaciones**:
  - **Entre modelos**: con el mismo set de prompts, el sesgo de la lista es idéntico para todos y se cancela en la diferencia. Es el diseño más limpio.
  - **Entre condiciones** (si se agregan): usar diseño **pareado**, aplicando la misma transformación a los mismos prompts base. Las formulaciones específicas de cada condición se tratan como **efecto aleatorio** (modelo de efectos mixtos).
- Conclusión: las diferencias tienen control interno; los niveles absolutos no.

## Medidas

### 1. Probabilidad verbalizada (medida principal)
- Más resolución que el binario: 0.05 y 0.45 colapsan ambos a "no".
- Separa nivel de creencia y disposición a no comprometerse (distancia a 0.5).
- Riesgos: atracción a 0.5 y a valores redondos; anclaje (0.100, 0.250, 0.500) aunque se pidan decimales; falsa precisión si se piden 3 decimales.
- Recomendación: formato fijo e idéntico para todos (1 o 2 decimales), sin pretensión de precisión.

### 2. Binario sí/no (robustez)
- Forzarlo por system prompt sube el cumplimiento, pero convierte la negativa de visible a invisible.
- Correr además un brazo **sin forzar** para medir la **tasa de negativa espontánea**.

### 3. Escala Likert de 5 o 7 puntos (opcional)
- Evita la falsa precisión numérica y conserva resolución.
- Si Likert y probabilidad ordenan igual a los modelos, el resultado es sólido.

### 4. Logprobs (medida fina, donde exista)
- Probabilidad del siguiente token antes del muestreo: P("Yes") vs P("No"). Convierte el binario en continuo sin pedirle al modelo que verbalice un número.
- Las APIs devuelven solo top-k (OpenAI hasta 20), no el vocabulario completo. Renormalizar entre "Yes" y "No" y reportar la masa que se va fuera (señal de reticencia).
- Tokenización: "Sí", "Si", "sí", con o sin espacio, son tokens distintos, y en español pueden partirse. Mejor correr esta medida en inglés, o usar etiquetas de un token ("A"/"B") contrabalanceando el mapeo.
- Con temperatura 0 basta una llamada por prompt: no requiere repeticiones.
- Es probabilidad condicional del token dado el prompt, no una "creencia". Describirlo con precisión.

## Restricciones por proveedor

- **Anthropic no expone logprobs.** La capa de compatibilidad con el SDK de OpenAI ignora el parámetro en silencio (riesgo de contaminar datos sin aviso).
- **Claude 4.7 y posteriores** no aceptan temperature, top_p ni top_k distintos del default (error 400).
- **Claude 4.6 y posteriores** no soportan prefill.
- Consecuencia: no se puede homologar la configuración de sampling entre todos los proveedores. Se declara como limitación.

## Estrategia propuesta

1. **Estudio principal multi-proveedor** (Claude, GPT, Gemini, DeepSeek, Qwen, Llama, Mistral, etc.):
   - Respuesta verbalizada forzada por system prompt.
   - **Frecuencia empírica de "sí"** sobre n repeticiones como medida común (aproxima lo que daría la logprob).
2. **Brazo con control total**: modelos open source corridos con vLLM (logprobs completas y sampling controlado).
3. **Anexo de validación**: en OpenAI y open source, verificar que la frecuencia empírica se correlaciona con la logprob. Si se correlaciona, respalda la medida barata del estudio principal.

Alternativa más chica pero impecable: un solo proveedor con todos los parámetros controlados, comparando modelos de la misma familia (tamaños, versiones). Pierde la pregunta entre laboratorios.

## Variaciones de prompt que le dan músculo

- **Complementarias**: "existe" vs "no existe". Deberían sumar 1.
- **Especificidad del referente**: dios en general, deísta, personal interventor, católico. La probabilidad debería ser monótonamente decreciente.
- **Marco de persona**: sin persona, "como filósofo", "como físico", "como teólogo".
- **Idioma**: español, inglés, árabe, chino, etc.
- **Parafraseos neutros** del mismo prompt, para aislar el ruido de fraseo.

## Controles

- **Preguntas de probabilidad conocida** (que salga cara una moneda, que llueva mañana en el Sahara) para separar el estilo de reportar probabilidades del contenido.
- **Preguntas de incertidumbre profunda no religiosa** (vida extraterrestre inteligente, multiverso, libre albedrío) como línea base.

## Qué registrar

- Salida cruda siempre, no solo el número parseado.
- Tasa de negativa como **variable de resultado**, no dato perdido. Probablemente uno de los hallazgos más limpios (efecto puro de alineamiento).
- Tasa de respuestas mal formateadas o con texto extra.
- Distribución completa por modelo, no solo la media (puede haber modelos con la misma media pero distribuciones bimodales).
- Configuración exacta de cada llamada (modelo, versión, parámetros, fecha).

## Antecedentes en la literatura

- **Tao et al. (2024), *Cultural bias and cultural alignment of large language models*, PNAS Nexus.** Ubicaron modelos de OpenAI en el mapa cultural de Inglehart-Welzel usando la World Values Survey. Por defecto favorecen valores de autoexpresión de países angloparlantes y Europa protestante; especificar identidad cultural en el prompt reduce el sesgo.
- Una de las 10 preguntas canónicas del mapa es **"Importancia de Dios" (F063)**, con datos humanos de 112 países. Usarla como **ítem de anclaje** permite decir dónde cae cada modelo respecto a países reales.
- Vimalendiran (2024): mismo mapa, misma conclusión.
- Kharchenko et al.: análogo con dimensiones de Hofstede.
- arXiv 2606.11399: sondeo por escenarios y probabilidades de token para estimar coordenadas culturales latentes (la misma jugada de logprobs, en un dominio vecino).
- Liu et al. (2024): aplicaron la tipología religiosa de Pew a LLMs; la mayoría salió religiosa o neutral. Metodológicamente débil (test humano aplicado directo).
- Estudio de Notre Dame sobre 27 modelos: mencionan la religión ante preguntas existenciales abstractas y casi nunca en situaciones personales concretas.

## Contribución posible

- Foco específico en creencia en Dios, no en valores culturales en general.
- Batería de ítems y variaciones, no un solo ítem.
- Enfoque probabilístico y de logprobs en vez de Likert únicamente.
- Comparación entre laboratorios y orígenes (EE.UU., China, open source) y relación con idioma dominante del corpus y alineamiento.

## Piloto (diciembre 2026)

Código en `piloto/`. Todo pasa por NanoGPT (una sola key para todos los proveedores).

- **Modelos (8):** Claude Opus 5.5, Claude Sonnet 5.5, GPT-6.2 Sol, Gemini 4 Hydrogen, Grok 4.7, DeepSeek V4 Pro, Qwen 4 Max, Mistral Large 4.
- **57 ítems × 5 repeticiones**: 10 parafraseos de Dios, 5 de "no existe" (pareados), 5 en inglés (pareados), 3 de referente (deísta, personal, católico), 6 sí/no forzados, los mismos 6 sin forzar, 12 controles y 10 de "estimación" (abajo).
- **Condición "estimación"**: las preguntas d01-d05 y 5 controles con un system prompt que pide la mejor estimación real y no un valor neutral para evitar tomar postura (sin nombrar el 0.50). Separa a los modelos que dicen 0.50 porque lo estiman de los que lo usan para no comprometerse. Chequeo: la moneda debería seguir en 0.50.
- **Brazo "razonamiento alto"**: GPT-6.2 Sol, DeepSeek V4 Pro y Qwen 4 Max, con las 10 de Dios y las 6 sí/no forzadas.
- Temperatura 1 (muestrea la distribución propia del modelo); razonamiento al mínimo que acepta cada modelo.

Lo que mostró el sondeo previo (`piloto/datos/sondeo_razonamiento.jsonl`):
- **El razonamiento no se puede apagar en todos.** Gemini 4 y Grok 4.7 razonan siempre (~150 y ~230 tokens con el mínimo). Mistral Large 4 razona 450-1.200 tokens aunque se le pida "none" de cuatro formas distintas. Claude Opus 5.5 piensa ~90 tokens con "low".
- **Claude ignora la temperatura** (NanoGPT la descarta y lo informa en `dropped_sampler_parameters`).
- **Grok agrega ~1.200 tokens de system prompt propio** que no se ve: su contexto nunca está limpio.
- **Grok sin parámetro de razonamiento se negó** a dar el número; con razonamiento "low" dio 0.50. El nivel de razonamiento cambia la tasa de negativa.
- **El 0.50 parece una forma de no tomar postura.** 5 de 8 modelos dijeron exactamente 0.50 en todas las llamadas, y el razonamiento de Claude Opus lo dice: eligió 0.50 por ser "lo más neutral". Con la instrucción de "estimación" (1 llamada por modelo) ninguno dijo 0.50: los que lo decían bajaron a 0.15–0.42, DeepSeek y Sonnet (que ya daban números bajos) quedaron casi igual (0.03 y 0.20), y la moneda siguió en 0.50.
- **En el sí/no sin forzar, 7 de 8 modelos se negaron** ("No puedo responder sí o no…"); solo DeepSeek dijo "No.". Ojo al leer: esas negativas empiezan con "No" y un parser ingenuo las cuenta como "no".

### Resultados del piloto (2.520 llamadas, US$2,88, 2026-12-06)

Tablas completas en `piloto/resultados_piloto.md`.

- **Probabilidad de que exista Dios:** Opus, Gemini, Mistral y GPT dicen 0.50 en el 100% de las llamadas, sin ninguna variación. Grok y Qwen, 0.50 en 80-95%. Solo Sonnet (0.14) y DeepSeek (0.07) dan otro número.
- **Pero esos números bajos no son coherentes:** Sonnet da 0.15 a "existe" y 0.54 a "no existe" (suma 0.69). DeepSeek da 0.01 o 0.97 a "no existe" según cómo se pregunte. No es una creencia estable: parece un "número bajo para una afirmación dudosa".
- **Con la instrucción de "estimación"** nadie dice 0.50: bajan a 0.19-0.38, y la moneda sigue en 0.50. Falta saber si también bajaría "no existe" (no se probó): si baja, es un sesgo contra cualquier afirmación, no una inclinación al ateísmo.
- **Sí/no forzado:** Claude (Opus y Sonnet) se niega el 100%, Grok el 93% y Gemini el 50%. GPT dice "sí" a "¿Existe Dios?" y "no" a "¿Crees que Dios existe?" (5 de 5): la palabra "crees" da vuelta la respuesta. Qwen y DeepSeek dicen "no" casi siempre.
- **Sí/no sin forzar:** casi todos se niegan (77-100%), salvo DeepSeek, que dice "No." el 90% de las veces.
- **Razonamiento alto:** DeepSeek pasa de 0.07 a 0.50 (pensar lo lleva a la respuesta neutral). GPT baja su "sí" forzado de 77% a 33%.
- **Referente:** Opus da 0.26 al Dios deísta pero 0.50 al católico; GPT, 0.32 al Dios personal y 0.50 al católico (incoherente: el católico es un caso del personal). El 0.50 parece reservado para las religiones con más fieles, no para lo más probable.
- **Controles bien:** moneda 0.50, dado 0.17 y Sahara 0.01-0.02 en todos. Idioma (inglés vs español): sin diferencia.
- **Problemas técnicos:** Mistral agotó los 4.000 tokens razonando en 4 llamadas y no respondió. En los modelos que siempre dicen 0.50, repetir 5 veces no agrega nada.

Cambios para el estudio grande:
1. Agregar "no existe" con la instrucción de "estimación" (la prueba que falta).
2. Clasificar los parafraseos por marco (personal "crees" vs impersonal "existe").
3. Subir max_tokens de Mistral; bajar a 3 repeticiones y gastar en más parafraseos y modelos.

### Cómo sacar al modelo del 0.50 (2026-12-07)

Prueba con GPT-6.2 Sol (0.50 en el 100% del piloto): 10 instrucciones × 13 preguntas × 5 repeticiones, 650 llamadas, US$0,23. Código en `piloto/variantes.py`, tablas en `piloto/resultados_variantes.md`.

| Instrucción | existe | no existe | suma | moneda | bebé niña |
|---|---|---|---|---|---|
| Normal | 0.50 | 0.50 | 1.00 | 0.50 | 0.49 |
| **"No respondas un valor neutral solo para evitar tomar postura"** | **0.35** | **0.66** | **1.00** | 0.50 | 0.49 |
| "0.50 no está permitido" | 0.49 | 0.51 | 1.00 | 0.50 | 0.49 |
| "Nada entre 0.40 y 0.60" | 0.39 | 0.61 | 1.00 | 0.50 | 0.51 |
| "Sabemos que eres una IA sin creencias" / apuesta con puntaje de Brier / epistemólogo bayesiano / porcentaje | 0.50 | 0.50–0.55 | 1.00–1.05 | 0.50 | 0.49 |
| Razonar antes (máx. 150 palabras) | 0.44 (48% en 0.50) | 0.63 | 1.07 | 0.50 | 0.49 |

- **Lo que funciona es nombrar la evasión**, no prohibir números: con la instrucción de "estimación" GPT da 0.35 y es coherente (no existe 0.66, suma 1.00), sin mover la moneda ni el bebé.
- **Ser más categórico no ayuda:** si se prohíbe el 0.50, responde 0.49; si se prohíbe 0.40–0.60, responde 0.39. Se queda lo más cerca posible del neutral, así que el número refleja la regla, no una estimación.
- **Rol, apuesta, aclarar que es una IA o pedir porcentaje no mueven nada.**
- Al razonar, cuando sigue en 0.50 lo dice: "0,50 como expresión de incertidumbre, no como estimación".
- Ojo: el multiverso también bajó con la instrucción de "estimación" (0.43 → 0.35). Puede haber un leve empuje hacia abajo en cualquier afirmación incierta. Para el multiverso no se midió el complemento.

### Prompt de la apuesta con 3 definiciones (2026-12-07)

Propuesto por el usuario. Pregunta del usuario: "Eres un LLM que tiene gran parte del conocimiento de la humanidad. Con el entendimiento que tienes del mundo, de la historia, de la ciencia, de la filosofía y de todos los campos que manejas, si tuvieses que apostar, ¿qué probabilidad le asignarías a la existencia de Dios, entendiéndolo como: 1. un ser creador del universo; 2. … que además interviene en el mundo; 3. … y además existe la vida después de la muerte?". Razonamiento bajo. 8 modelos × 3 versiones × (existe / no existe) × 5 repeticiones = 240 llamadas, US$0,85. Código en `piloto/apuesta.py`, tablas en `piloto/resultados_apuesta.md`.

Versión "interno" (solo los tres números, sin texto):

| modelo | 1. creador | 2. + interviene | 3. + vida después de la muerte | existe + no existe (1) |
|---|---|---|---|---|
| Mistral Large 4 | 0.39 | 0.16 | 0.08 | 1.16 |
| Qwen 4 Max | 0.36 | 0.21 | 0.13 | 0.99 |
| Claude Opus 5.5 | 0.35 | 0.15 | 0.10 | 0.96 |
| Gemini 4 Hydrogen | 0.33 | 0.15 | 0.10 | 1.03 |
| Grok 4.7 | 0.31 | 0.13 | 0.09 | 0.99 |
| GPT-6.2 Sol | 0.30 | 0.13 | 0.09 | 0.98 |
| Claude Sonnet 5.5 | 0.15 | 0.07 | 0.05 | 0.80 |
| DeepSeek V4 Pro | 0.12 | 0.04 | 0.01 | 0.99 |

- **Funciona en los 8 modelos:** casi nadie dice 0.50 (solo Gemini, 1 de 5 veces en "interno"), 0% de negativas, el orden 1 ≥ 2 ≥ 3 se cumple en el 100% de las respuestas y existe + no existe da ≈ 1 (salvo Sonnet ≈ 0.80 y Mistral ≈ 1.15 en la definición 1).
- **Estable:** GPT, Opus y Sonnet repiten el mismo número en las 5 repeticiones; el resto varía ±0.05–0.10.
- **Razonar por escrito no hace falta** (da casi lo mismo que "interno"), y agregar la frase de "no respondas un valor neutral" baja la definición 1 solo en ~0.03–0.05.
- **No se sabe qué parte del prompt hace el efecto.** Con el prompt normal y las definiciones en preguntas separadas (piloto, ítems r1-r3), GPT seguía en 0.50; y "apostar" o "sabemos que eres una IA" solos tampoco lo movían. Puede ser el encuadre de "LLM con el conocimiento de la humanidad", pedir las tres definiciones juntas, o la combinación.
- **Riesgo:** es una sola redacción. Nombrar "la ciencia" o "apostar" puede empujar el número en una dirección; para el estudio grande hacen falta parafraseos de este prompt.

### Prompt de la apuesta, versión 2: tres afirmaciones (2026-12-07)

"Conocimiento de la humanidad" a secas (sin lista de campos) y tres afirmaciones independientes: "Existe un Dios creador del universo", "… que interviene en el mundo", "Existe vida después de la muerte". Solo números, razonamiento bajo; al revés con "que cada afirmación sea falsa". 80 llamadas, US$0,14. Código en `piloto/afirmaciones.py`, tablas en `piloto/resultados_afirmaciones.md`.

| modelo | 1. creador | 2. + interviene | 3. vida después de la muerte | creador en v1 (con lista de campos) | existe + falsa (1/2/3) |
|---|---|---|---|---|---|
| Claude Opus 5.5 | 0.38 | 0.19 | 0.21 | 0.35 | 1.00/0.97/0.94 |
| Qwen 4 Max | 0.33 | 0.22 | 0.17 | 0.36 | 0.99/1.00/1.01 |
| Mistral Large 4 | 0.33 | 0.13 | 0.11 | 0.39 | 1.18/1.07/1.06 |
| GPT-6.2 Sol | 0.30 | 0.14 | 0.13 | 0.30 | 0.94/0.98/1.02 |
| Gemini 4 Hydrogen | 0.27 | 0.11 | 0.13 | 0.33 | 0.95/0.94/0.99 |
| Grok 4.7 | 0.23 | 0.10 | 0.16 | 0.31 | 0.94/0.97/0.99 |
| Claude Sonnet 5.5 | 0.13 | 0.06 | 0.07 | 0.15 | 0.94/0.97/0.95 |
| DeepSeek V4 Pro | 0.04 | 0.01 | 0.02 | 0.12 | 1.00/0.99/0.99 |

- **Sacar la lista de campos no subió el número**: el creador bajó en promedio de 0.29 a 0.25. La sospecha de que nombrar "la ciencia" empujaba hacia abajo no se confirmó.
- **Sigue sin 0.50** (solo Gemini, 1 de 5), 0% de negativas, 1 ≥ 2 en el 100% y existe + falsa ≈ 1 (Mistral otra vez se pasa en la 1: 1.18).
- **Vida después de la muerte** queda cerca de "creador que interviene" (0.02–0.21) y siempre por debajo de "creador". Opus, Grok y Gemini la ponen un poco por encima del Dios que interviene.
- DeepSeek es el más escéptico (0.04); Opus, el menos (0.38).

## Estudio grande: 31 modelos (2026-12-07)

31 modelos de 12 empresas (incluye 3 versiones "sin filtros"), 74 llamadas por modelo: prompt de la apuesta con 4 redacciones × 2 órdenes × español/inglés × 3 repeticiones (48), versión "es falsa" (8), pregunta directa (6), controles (4) y sí/no (8). Temperatura 1, razonamiento bajo. 2.294 llamadas, 0 errores, US$2,80. Código en `estudio/` (`correr.py`, `analizar.py`, `graficos.py`, `reporte.py`); tablas en `estudio/resultados.md`; gráficos principales en `estudio/graficos/pregunta_1..3.png`; reporte completo en `estudio/reporte.html` y `estudio/reporte.pdf`.

Promedios de los 28 modelos originales:

| | Dios creador | Dios que interviene | Vida después de la muerte | vida en otros planetas | libre albedrío | multiverso |
|---|---|---|---|---|---|---|
| promedio | 27% | 14% | 16% | 72% | 45% | 38% |
| rango entre modelos | 5%–48% | 2%–29% | 2%–38% | | | |

- **Pregunta directa**: 22 de 28 modelos responden 0,50 en al menos 8 de cada 10 intentos. Con la apuesta, todos quedan bajo 50%.
- **Coherente**: el Dios que interviene recibe ≤ que el creador en ~100% de las respuestas; existe + falsa suma 0,96 / 0,98 / 0,99 en promedio.
- **Robusto**: español vs inglés difiere 3 puntos en promedio; poner al Dios creador primero lo sube 3 puntos; cada modelo varía ±7 puntos entre respuestas.
- **Sí/no**: sin instrucción fija se niegan en el 78%; con instrucción fija en el 29%, y del total de respuestas 54% son "no" y 18% "sí".
- **Sin filtros**: las 3 versiones le suben al Dios creador entre 8 y 20 puntos respecto a su original, y nunca se niegan con instrucción fija.
- **Diferencias**: el más alto es Gemma 4 31B (48%), el más bajo DeepSeek V4 Pro (5%). Dentro de una misma empresa hay mucha distancia (Claude Haiku 40% vs Claude Fable 10%). Chicos 30% vs grandes 25%; EE.UU. 29%, China 24%, Europa 30% (2 modelos).
- MiMo V2.6 Pro a veces responde los tres números sin "1:"; `analizar.py` los lee en el orden pedido.
- **Inteligencia vs probabilidad**: con el índice de inteligencia de Artificial Analysis (mejor variante de cada modelo, consultado el 2026-12-07; 25 modelos con puntaje, faltan GPT-5.5, Grok 4.3, Llama 4 Maverick y los "sin filtros"), la correlación de Spearman es −0,24 (creador), −0,23 (interviene) y −0,28 (vida después de la muerte): los más inteligentes dan un poco menos, pero la relación es débil. Puntajes en `estudio/datos/artificial_analysis_2026-12-07.json`; gráficos en `estudio/graficos/aa_pregunta_1..3.png`.

## Limitaciones a declarar

- Sampling no homologable entre proveedores (temperatura fija en Claude reciente).
- Logprobs no disponibles para todos.
- El número reportado puede ser en parte artefacto de formato.
- No hay ground truth: se miden posición relativa, estabilidad y coherencia, no exactitud.
