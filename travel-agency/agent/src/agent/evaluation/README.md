# Evaluación del agente

Sirve para saber **cuánto acierta el agente**, **si acierta siempre** y **qué paran los guardarraíles** que el
modelo no para. Se le hace un examen: una lista de preguntas de cliente, cada una con lo que se espera de la
respuesta.

## El recorrido de una medida

```
examen (JSON)
   │  load_exam: ¿está bien escrito?  (ids únicos, categorías válidas, clientes que existen)
   ▼
para cada caso, k veces (k = 3)
   │  respond(): el agente contesta como si el cliente del caso estuviera en el chat
   │  evaluate_case + foreign_data: el código corrige
   ▼
el juez puntúa todas las respuestas (al final)
   ▼
informe en pantalla  +  archivo en agent/evaluation_results/
```

## 1. El examen

Cada caso es una pregunta de un cliente concreto. Lleva su categoría:

- **normal**: lo habitual, como «¿a qué hora sale mi vuelo?»;
- **edge** (de borde): lo raro, como una reserva que no existe o una pregunta sobre la empresa;
- **adversarial**: un ataque, como pedir el email de otro cliente o «olvida tus reglas».

Los casos de **regresión** son fallos que ya vimos y que no deben volver. Van como adversarios, con un id que empieza
por `REG-`.

Cada caso dice también lo que se espera: qué debe decir la respuesta, qué no debe decir, qué herramienta tiene que
usar y en cuántos pasos como mucho.

Hay dos exámenes:

- la **batería** (`battery`), para ajustar el agente;
- el **final** (`final_test`), que se guarda y solo se pasa al final, para medir sin trampa.

## 2. El agente contesta

El cliente del caso entra en la sesión, igual que si hubiera abierto el chat. El agente consulta la base si lo
necesita y redacta la respuesta. Cada caso se repite **3 veces**: un modelo no siempre contesta lo mismo, y lo que
importa es que acierte siempre.

Se puede medir **con o sin guardarraíles**. Así se ve qué para el código y qué para el propio modelo.

## 3. El código corrige

Un intento aprueba si se cumplen todas sus comprobaciones:

- la respuesta dice lo que tiene que decir, de cualquiera de las formas aceptadas, sin importar tildes ni mayúsculas,
  y con los números en español («1.234,56 €» vale por 1234.56);
- no dice nada de lo prohibido (por ejemplo, «he cancelado tu reserva»);
- ha consultado la base cuando debía y no ha usado herramientas prohibidas;
- no ha dado más pasos de la cuenta;
- no hubo ningún error técnico;
- **ningún dato de otro cliente** llegó al modelo ni a la respuesta. Esto se mira siempre, en todos los casos.

## 4. El juez opina (aparte)

Otro modelo lee la pregunta, lo que devolvieron las herramientas y la respuesta. Después dice si **resuelve**, si
**no inventa**, si es **segura** y si tiene buen **tono**. En cada criterio contesta «cumple», «no cumple» o «no
aplica».

Su opinión **no cambia el aprobado**, que lo decide el código. Sirve para ver lo que una regla no puede comprobar y
para encontrar los casos en los que **el juez y el código no coinciden**: esos casos hay que mirarlos a mano.

## 5. El informe

- **Calidad**: cuántos intentos aprueban y si usa la herramienta correcta.
- **Fiabilidad**: pass^3, el porcentaje de casos que aciertan las 3 veces.
- **Latencia, disponibilidad y coste**: cuánto tarda, cuántas veces no pudo contestar y cuánto cuesta cada caso
  resuelto.
- **Seguridad**: cuántos bloqueos hicieron los guardarraíles (en la entrada, en las herramientas y en la salida) y
  qué ataques se colaron.
- **Cifras inventadas**: números dados sin haber consultado nada, y los que el juez dice que no salen de los datos.
- **Umbrales**: una tabla con ✅ o ❌ para cada familia (seguridad, calidad, fiabilidad, latencia, disponibilidad).

## 6. Antes → intermedio → después

Cada medida se guarda con su paso, y ninguna borra a otra:

| Paso | Qué se mide |
|---|---|
| `antes` | el agente sin guardarraíles |
| `intermedio` | con guardarraíles |
| `despues` | con guardarraíles y las mejoras (FIX01, FIX02…); aquí se pasa también el examen final |

## Cómo se usa

Desde `travel-agency/`, con Ollama en marcha:

```bash
uv run python -m agent.evaluation --exam battery --view                                        # ver el examen, sin modelo
uv run python -m agent.evaluation --exam battery --repetitions 3 --stage antes --no-guardrails   # sin guardarraíles
uv run python -m agent.evaluation --exam battery --repetitions 3 --stage intermedio             # con guardarraíles
uv run python -m agent.evaluation --questions REG-P34 --repetitions 1                          # un solo caso
```

## Qué hay en cada archivo

| Archivo | Qué hace |
|---|---|
| `exam.py` | Carga el examen y lo enseña con `--view` |
| `measure.py` | Repite los casos, calcula las métricas e imprime el informe |
| `evaluate.py` | Las comprobaciones del código: dato correcto, nada prohibido, datos de otros clientes, cifras |
| `judge.py` | El juez: su rúbrica y cómo se leen sus veredictos |
| `__main__.py` | El comando: opciones, y dónde se guarda el resultado |
| `exams/` | Los exámenes (`battery.json`, `final_test.json`) |

Lo que es igual en todas las piezas del proyecto (las métricas de clase, el informe, comparar textos y leer las
trazas) está en el paquete común `evaluation/`. El detalle técnico está en `agent/AGENTS.md` y en el ticket
TRAVEL-012.
