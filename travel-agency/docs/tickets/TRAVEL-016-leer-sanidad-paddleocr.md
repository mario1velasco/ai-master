# TRAVEL-016 · Leer la guía de Sanidad con PaddleOCR-VL y guardar la lectura

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones, y
> también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los comentarios, la
> documentación y el texto que lee el modelo van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Task |
| Carpeta del proyecto | `travel-agency/` (`rag/conversion/`) |
| Estado | En desarrollo (2026-12-03) |
| Creado | 2026-12-03 |
| Etiquetas | rag, fase-4, conversión, ocr, paddleocr |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** una lectura guardada de la guía de Sanidad hecha con
PaddleOCR-VL, **para que** la conversión de TRAVEL-015 tenga su texto en orden, con títulos y tablas, sin depender de
su capa de texto rota ni de tener PaddleOCR instalado.

## Contexto

`salud/sanidad_la_salud_tambien_viaja_2025.pdf` (49 páginas, 22 MB) es un folleto maquetado. Su capa de texto existe,
pero PyMuPDF la saca rota (página 34: «No / No dejes para el f / dejes para el final…», «Inter / acunación
Internacional / nacional», «l entorno», el título al final) y tiene tablas en 17 páginas. Las páginas 1–3 son la
portada, una página en blanco y la portada otra vez. TRAVEL-015 monta su Markdown desde una lectura guardada y, si
falta, lo da como fallido (`missing_reading`). Este ticket genera esa lectura, igual que `08_leer_documentos.py
--guardar` en clase: PaddleOCR en un entorno aparte, la lectura en JSON y el resto del proyecto trabajando con lo
guardado.

**Referencias leídas:** tema 7 S3: `practica/sesion_3/08_leer_documentos.py` (`png()` a 150 ppp, `modelo()` con
`PaddleOCRVL(engine="transformers", use_chart_recognition=True, markdown_ignore_labels=["number"])`, `leer_vl`,
`guardar()` con calentamiento, `equipo()` y el formato del JSON), `asistente/lectura.py`, `requirements_ocr.txt`
(entorno `.venv-ocr`, `paddleocr[doc-parser]==3.7.0`, `transformers>=5.10,<6`, torch con CUDA, `numpy<2` solo en el
Jetson) y `clase_03/CLAUDE.md` (tiempos: ~25 s/página en el Jetson y ~40 s/página en CPU).

**Desvíos respecto al patrón de clase:**
- GTX 1650 de 4 GB (sin bf16) en vez del Jetson: hay que medir antes si PaddleOCR-VL cabe en la GPU; si no, CPU.
- Solo PaddleOCR-VL (sin PP-OCRv6 ni VLM general): el Markdown con tablas es lo único que usa TRAVEL-015.
- El entorno aparte es un venv fuera del uv workspace (como `.venv-ocr`), con Python 3.12 (`.python-version` del
  proyecto) y no el 3.10 del Jetson.
- **El script va en el paquete** (`rag/src/rag/conversion/paddleocr_reading.py`, decidido con Mario el 2026-12-03) y
  no en `rag/conversion/`: así tiene tests (AC-5 y el formato de AC-2, con un PaddleOCR falso) y pasa ruff y ty. Se
  lanza como archivo con `.venv-ocr/bin/python`; solo importa la biblioteca estándar, PyMuPDF y PaddleOCR (dentro de
  `_paddle()`, como en clase), y comprueba la huella con una función propia (`convert.py` necesita dependencias que
  `.venv-ocr` no tiene).
- **Las imágenes de las páginas, en una carpeta temporal de cada ejecución**: en clase `png()` las guarda en
  `/tmp/droplab_paginas/` y las reutiliza; aquí un test con otro PDF del mismo nombre dejaría imágenes que la lectura
  real usaría.

## Alcance

**Dentro**
- Entorno aparte con sus requisitos fijados en `rag/conversion/` y las instrucciones para crearlo.
- Medida de una página en la GTX 1650 (o en CPU, si no cabe) antes de leer el documento entero.
- Script que lee las 49 páginas y guarda la lectura en JSON con el formato de `08 --guardar`.
- La lectura guardada en git (decidido con Mario el 2026-12-03: es cara de repetir y la licencia de Sanidad permite
  reutilizarla).
- Revisión de una muestra de páginas frente a su imagen.

**Fuera**
- Montar el Markdown, el front matter, la comprobación con la capa de texto y los eventos (TRAVEL-015).
- Otros PDF: las leyes van por la capa de texto.

## Criterios de aceptación

### Camino feliz

**AC-1 — La GPU se mide antes de leer todo**
- **Dado** el entorno aparte creado con sus instrucciones
- **Cuando** se lee una página con tablas (la 34) en la GTX 1650
- **Entonces** queda anotado en el ticket si cabe en la GPU, los segundos de carga, los segundos de la página y la
  VRAM usada (`nvidia-smi`); si no cabe, lo mismo en CPU

**AC-2 — La lectura de las 49 páginas queda guardada**
- **Dado** el entorno aparte y el PDF de Sanidad con la huella de `SOURCES.md`
- **Cuando** se lanza el script de lectura
- **Entonces** queda un JSON con las 49 páginas, cada una con su número, su capa de texto, el Markdown de
  PaddleOCR-VL y sus segundos, y en la cabecera el PDF, la fecha, el equipo, el modelo y la carga
- **Y** `python -m json.tool` lo valida y TRAVEL-015 lo convierte sin `missing_reading`

**AC-3 — La muestra revisada no tiene texto inventado**
- **Dado** el Markdown de las páginas 7, 19, 34 y 41 (con tablas) y de una página de solo texto
- **Cuando** Mario lo revisa frente a la imagen de cada página
- **Entonces** no hay palabras ni cifras que no estén en la página, las tablas salen como tablas y el orden de
  lectura es el de la página; lo que falle queda anotado en el ticket

### Casos límite

**AC-4 — Las páginas sin texto no se rellenan**
- **Dado** las páginas 1–3 (portada, página en blanco y portada)
- **Cuando** se revisa su lectura
- **Entonces** la 2 sale vacía y la 1 y la 3 solo con el texto visible de la portada

### Errores

**AC-5 — El script no lee un PDF que no es el de `SOURCES.md`**
- **Dado** un PDF de Sanidad cuya huella no es la de su fila de `SOURCES.md`
- **Cuando** se lanza el script
- **Entonces** termina con un mensaje que lo dice y no escribe ni cambia el JSON guardado

### No funcionales

**AC-6 — El workspace no cambia**
- **Dado** el entorno aparte creado y el JSON guardado
- **Cuando** se mira el workspace con `git diff -- uv.lock '*/pyproject.toml'`
- **Entonces** no hay cambios: PaddleOCR no entra en el uv workspace

## Definición de hecho

- [ ] Cada AC comprobado con la revisión o el comando que dice
- [ ] Toda la suite del proyecto en verde (`uv run pytest`)
- [ ] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde (el script incluido)
- [ ] `rag/AGENTS.md` (cómo crear el entorno y relanzar la lectura) y la fila de `docs/AGENTS.md` actualizados
- [ ] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- Configuración de PaddleOCR-VL igual que en clase (`use_chart_recognition=True`, `markdown_ignore_labels=["number"]`,
  página a 150 ppp), con `device="gpu:0"` o `"cpu"` según AC-1.
- El JSON va en `rag/conversion/readings/`, en la misma ruta que el PDF en `corpus/`
  (`readings/salud/sanidad_la_salud_tambien_viaja_2025.json`, AC-16 de TRAVEL-015), y los requisitos del entorno en
  `rag/conversion/requirements_ocr.txt`; TRAVEL-015 lee el JSON desde ahí.
- En CPU, unos 30–40 min para las 49 páginas: aceptable, porque se hace una vez y se guarda.

**Preguntas abiertas**
- Si PaddleOCR-VL no cabe ni va en CPU con la versión fijada en clase, decidir con Mario la alternativa antes de
  seguir (otra versión de PaddleOCR o PP-StructureV3).
