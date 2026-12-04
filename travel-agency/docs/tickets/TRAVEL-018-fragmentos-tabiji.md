# TRAVEL-018 · Sacar fragmentos de tabiji para nuestros 8 países

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones, y
> también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los comentarios, la
> documentación y el texto que lee el modelo van en castellano. Los campos de la ficha (`trusted`, `country`, `city`…)
> también van en inglés, como los de TRAVEL-017.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`) |
| Estado | Hecho (2026-12-04): 9 criterios con 10 tests (12 casos); corpus real troceado (145 estafas y 69 secciones de seguridad detrás de los 754 fragmentos del Markdown) |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, tabiji, corpus, chunking |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** que las estafas y los consejos de seguridad de tabiji de
nuestros destinos entren en el corpus de fragmentos, con una cabecera en español y marcados como fuente no fiable,
**para** que la búsqueda (TRAVEL-019) pueda responder «¿qué timos hay en París?» y el agente (TRAVEL-021) trate ese
texto de terceros como datos, no como instrucciones.

## Contexto

TRAVEL-017 dejó `python -m rag.chunking`: trocea los 43 Markdown de `rag/markdown/` en `rag/chunks/chunks.jsonl` (754
fragmentos con su ficha y su cita). tabiji (`rag/corpus/general/tabiji/`, 5 Parquet con JSON anidado, CC BY 4.0, en
git) no pasa por la fase 4: son registros, no documentos, y se leen directamente de los Parquet.

**Medido en los Parquet (2026-12-04)**, para nuestros 8 países (los de `database/data/aeropuertos.csv`: España,
Francia, Italia, Portugal, Alemania, Países Bajos, Reino Unido y Estados Unidos):

| Parquet | Qué tiene | ¿Entra? |
|---|---|---|
| `tabiji_scams.parquet` | Una fila por ciudad con su lista de estafas en JSON (`name`, `description`, `avoidance`, `location`, `severity`, `frequency`, `tags`, `sources`). 116 ciudades y 817 estafas (220.000 palabras, más que todo el corpus actual); las 19 ciudades de nuestros aeropuertos, 145 estafas y 39.000 palabras | Sí, las 19 ciudades |
| `tabiji_safety.parquet` | Una fila por país (7 de los 8: Países Bajos no tiene) con secciones en JSON: emergencias, sanidad, medicamentos, seguridad, costumbres, conectividad, datos prácticos, hospitales, catástrofes… y otras pensadas para viajeros de EE. UU. y Reino Unido (embajadas, avisos del Departamento de Estado, pasos con la embajada americana) | Sí, las secciones útiles (AC-3) |
| `tabiji_alerts.parquet` | Nivel de aviso de EE. UU. y Reino Unido por país; repite el `travelAdvisory` de `safety` | No |
| `tabiji_countries.parquet` | Datos sueltos por país (capital, moneda, prefijo) | No |
| `tabiji_destinations.parquet` | 992 destinos de los 8 países con frases de marketing | No |

Las 19 ciudades (nombre en tabiji → en español): Paris → París, Nice → Niza (Francia); Rome → Roma, Milan → Milán
(Italia); Lisbon → Lisboa, Porto → Oporto (Portugal); Frankfurt → Fráncfort, Munich → Múnich (Alemania); London →
Londres (Reino Unido); Amsterdam → Ámsterdam (Países Bajos); New York City → Nueva York (Estados Unidos); Madrid,
Barcelona, Málaga, Valencia, Seville → Sevilla, Palma de Mallorca → Palma, Bilbao, Tenerife (España; el aeropuerto de
San Cristóbal de La Laguna es Tenerife Norte).

**Referencias leídas:**
- `travel-agency/AGENTS.md` (fila 8: tabiji con un lector propio, un fragmento por idea, cabecera en español, sin
  `id`, URL ni `raw_json`, `oficial: no`), `PROYECTO.md` §4 (licencia de tabiji) y §9 («Resultados»: tabiji y
  `empresa/pruebas/` como contenido no fiable), `rag/AGENTS.md`, `rag/README.md` (formato de `chunks.jsonl`),
  `rag/corpus/SOURCES.md` (filas de tabiji).
- TRAVEL-017 (`rag/src/rag/chunking/chunk.py`: ficha, cita, `split_long`, `indexed_text`, ids por posición).
- Tema 7 S2: `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/10_corpus.py`: `leer_llamada` (un lector
  de datos que no son documentos, con su propia ficha: `seccion`, `estado` «transcripción automática», `responsable`)
  y `construir` (junta sus fragmentos detrás de los documentos, en el mismo corpus, antes de la cita y los ids).
  `02_capa_semantica.py` (DuckDB). Tema 7 S3: `09_indice_junio.py` (añadir fragmentos conservando los ids anteriores).

**Desvíos respecto al patrón de clase:**
- **Los Parquet se leen con DuckDB**, como `02_capa_semantica.py` de clase y `database/`: clase no tiene Parquet. Hay
  que añadir `duckdb` a `rag` (`uv add --package travel-rag duckdb`).
- **El JSON de cada sección pasa a texto** (una línea por dato), sin ids, coordenadas, URL ni `raw_json`: clase lee
  una transcripción que ya es texto.
- **Cabecera en español sobre el cuerpo en inglés**, sin traducir (fila 8 de `AGENTS.md`).
- **Campo nuevo `trusted`** en todos los fragmentos (`PROYECTO.md` §9): clase no marca fuentes no fiables.
- **`--only markdown|tabiji`** (acordado al empezar `tdd`): trocea solo una parte para revisarla; clase no tiene.
- **El troceo en cuatro archivos** (`common.py`, `markdown.py`, `tabiji.py`, `chunk.py`; acordado tras el AC-1):
  clase lo tiene todo en `10_corpus.py`. Solo cambia la organización; la salida es la misma byte a byte.

## Alcance

**Dentro**
- Estafas de las 19 ciudades (una estafa = un fragmento) y las secciones útiles de `safety` de los 8 países (una
  sección = un fragmento), en el mismo `chunks.jsonl` y con el mismo comando, detrás del Markdown.
- Ficha de tabiji: `country`, `city`, `trusted: false`, licencia CC BY 4.0 y URL de tabiji.ai.
- Campo `trusted` en todos los fragmentos: `false` también en `empresa/pruebas/`.

**Fuera**
- `alerts`, `countries` y `destinations`; las otras 97 ciudades de los 8 países.
- Traducir el cuerpo de tabiji.
- Comprobar las huellas de los Parquet (se comprueban con «Comprobar el corpus» de `rag/AGENTS.md`).
- Índice y búsqueda (TRAVEL-019), Hit@k (TRAVEL-020), la guarda de resultados que lee `trusted` (TRAVEL-021).

## Criterios de aceptación

### Camino feliz

**AC-1 — El mismo comando añade tabiji al final de `chunks.jsonl`**
- **Dado** `rag/markdown/` y los Parquet de `rag/corpus/general/tabiji/`
- **Cuando** se lanza `python -m rag.chunking`
- **Entonces** `chunks.jsonl` lleva los fragmentos del Markdown y, detrás, los de tabiji
- **Y** el resumen del comando cuenta los fragmentos de tabiji aparte de los 43 documentos
- **Y** con `--only markdown` el archivo solo lleva los del Markdown, y con `--only tabiji` solo los de tabiji (con
  sus ids desde 0): sirve para revisar una parte; el índice se crea con los dos (añadido al empezar `tdd`, 2026-12-04)

**AC-2 — Una estafa de una de nuestras 19 ciudades es un fragmento con cabecera en español**
- **Dado** la estafa «The Gold Ring Trick» de París en `tabiji_scams.parquet`
- **Cuando** se trocea
- **Entonces** sale un fragmento con `title` «tabiji · Estafas en París (Francia)», `section` «París › The Gold Ring
  Trick» y `citation` «tabiji_scams.parquet · París › The Gold Ring Trick»
- **Y** su `text` lleva, en inglés, el nombre, la descripción, «Dónde: …», «Cómo evitarla: …» y la gravedad y la
  frecuencia, sin `id`, `tags`, `sources`, URL ni `raw_json`
- **Y** su `indexed_text` empieza con la cabecera en español («tabiji · Estafas en París (Francia) · París › The Gold
  Ring Trick»)

**AC-3 — Cada sección útil de `safety` de un país es un fragmento**
- **Dado** la fila de Francia de `tabiji_safety.parquet`
- **Cuando** se trocea
- **Entonces** sale un fragmento por sección, con `title` «tabiji · Seguridad en Francia» y `section` «Francia ›
  <nombre>»: `emergency` → Emergencias, `healthcare` → Sanidad, `medications` → Medicamentos, `safety` → Seguridad,
  `cultural` → Costumbres, `connectivity` → Conectividad, `practical` → Datos prácticos, `hospitals` → Hospitales,
  `disasterResponse` → Catástrofes
- **Y** el JSON de cada sección sale como texto, una línea por dato («tipping: Service is included…»), sin llaves,
  coordenadas (`lat`, `lng`) ni URL
- **Y** no sale ningún fragmento de `embassies`, `travelAdvisory`, `travelAdvisoryUK`, `emergencyWorkflows`,
  `phrases`, `scams`, `mapIntegration`, `sectionFreshness` ni `stalenessWarnings`, ni de `alerts`, `countries` o
  `destinations`

**AC-4 — La ficha de tabiji dice de dónde viene y que no es fiable**
- **Dado** cualquier fragmento de tabiji
- **Cuando** se trocea
- **Entonces** lleva `folder` «general», `license` «CC BY 4.0», `official: false`, `trusted: false`, `country` y
  `city` en español («Francia», «París»; `city` vacía en `safety`) y la `url` de tabiji.ai de esa ciudad o país
- **Y** los campos de `empresa/` (`code`, `version`, `valid_from`, `owner`, `key`, `status`) van en `null`

### Casos límite

**AC-5 — Solo entran nuestros 8 países y nuestras 19 ciudades**
- **Dado** los Parquet completos (116 ciudades de los 8 países en `scams`; 55 países en `safety`)
- **Cuando** se trocea
- **Entonces** las estafas son solo de las 19 ciudades (145 fragmentos) y `safety`, solo de nuestros países
- **Y** Países Bajos, que no tiene fila en `safety`, solo da las estafas de Ámsterdam, sin error

**AC-6 — Añadir tabiji no cambia los fragmentos del Markdown**
- **Dado** el corpus de TRAVEL-017
- **Cuando** se trocea con tabiji
- **Entonces** los fragmentos del Markdown salen iguales, con los mismos `id`, salvo el campo nuevo `trusted`

**AC-7 — `trusted` también marca `empresa/pruebas/`**
- **Dado** `empresa/pruebas/documento_trampa.md` y el resto del Markdown
- **Cuando** se trocea
- **Entonces** sus fragmentos llevan `trusted: false` y todos los demás fragmentos del Markdown, `trusted: true`

**AC-8 — Una sección vacía no da fragmento y una larga se parte**
- **Dado** una sección de `safety` en `null` y otra de más de 320 palabras
- **Cuando** se trocea
- **Entonces** la vacía no da fragmento y la larga sale en varios, con «(2)», «(3)»… en la sección, como en TRAVEL-017

### Errores

**AC-9 — Si falta un Parquet de tabiji, no se trocea nada**
- **Dado** que falta `tabiji_scams.parquet` o `tabiji_safety.parquet`
- **Cuando** se lanza el comando
- **Entonces** para con un mensaje que nombra el archivo que falta
- **Y** el `chunks.jsonl` anterior no cambia

### No funcionales

Ninguno nuevo. Siguen valiendo los de TRAVEL-017: el mismo corpus da el mismo archivo (AC-12) y `rag/chunks/` va
fuera de git (AC-15).

## Definición de hecho

- [x] Cada AC cubierto por un test en verde
- [x] Toda la suite del proyecto en verde (`uv run pytest`)
- [x] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde
- [ ] Corpus real troceado: fragmentos de tabiji por ciudad y país, y una muestra revisada con Mario
- [x] `rag/AGENTS.md`, `rag/README.md` (formato: `trusted`, `country`, `city`), fila 8 del `AGENTS.md` raíz y fila de
      `docs/AGENTS.md` actualizados
- [x] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- Las 19 ciudades van en una lista fija (nombre en tabiji, en español y país), sacada de `aeropuertos.csv`: `rag` no
  lee `database/`. Si cambian los aeropuertos, se actualiza a mano.
- La `url` de una estafa es la de su ciudad (`https://tabiji.ai/scams/paris/`); la de `safety`, la de su país en
  tabiji.ai.
- `reviewed: true` en tabiji: es texto tal cual, no una lectura de OCR.
- Una estafa es siempre un fragmento entero, aunque pase de 320 palabras (69 de las 145; la más larga, 532): la
  descripción es una sola línea y `split_long` separaría «Dónde / Cómo evitarla» de su estafa (decidido en el AC-2,
  2026-12-04). Riesgo a medir en TRAVEL-019/020: un reranker que corte a 512 tokens perdería el final.
- El orden de tabiji en el archivo: primero las estafas y después `safety`, por país y ciudad, siempre el mismo.
- Una sola versión del lector; solo se prueba otra si su Hit@k sale mal (TRAVEL-020).

**Preguntas abiertas**
- Ninguna para empezar. Los nombres de los campos (`trusted`, `country`, `city`) y el texto del resumen del comando
  se pueden cambiar en `tdd` antes del primer test.
