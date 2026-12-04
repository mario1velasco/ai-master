# TRAVEL-016 · Leer la guía de Sanidad con PaddleOCR-VL y guardar la lectura

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones, y
> también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los comentarios, la
> documentación y el texto que lee el modelo van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Task |
| Carpeta del proyecto | `travel-agency/` (`rag/conversion/`) |
| Estado | Hecho (2026-12-03): lectura de las 49 páginas guardada en la GPU; errores de la muestra anotados en AC-3 |
| Creado | 2026-12-03 |
| Etiquetas | rag, fase-4, conversión, ocr, paddleocr |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** una lectura guardada de la guía de Sanidad hecha con
PaddleOCR-VL, **para que** la conversión de TRAVEL-015 tenga su texto en orden, con títulos y tablas, sin depender de
su capa de texto rota ni de tener PaddleOCR instalado.

## Contexto

`salud/sanidad_la_salud_tambien_viaja_2025.pdf` (49 páginas, 22 MB) es un folleto maquetado. Su capa de texto existe,
pero PyMuPDF la saca rota (página 34: «No / No dejes para el f / dejes para el final…», «Inter / acunación
Internacional / nacional», «l entorno», el título al final) y tiene tablas en 17 páginas (corregido en la revisión de
AC-3: solo hay una, el índice). Las páginas 1–3 son la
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
- **Medido el 2026-12-03** (`--page 34`, torch 2.8.0+cu126, PaddleOCR 3.7.0): **cabe en la GPU**. Pico de VRAM
  3.273 MiB de 4.096 (`nvidia-smi` cada 0,5 s; ~525 MiB eran del escritorio). Página 34: **13,3 s** (en el Jetson de
  clase, 25–34 s). Carga del modelo: 441 s la primera vez, con la descarga de los modelos (2,0 GB en
  `~/.paddlex/official_models/`); sin descarga, 9,4 s (cabecera `carga` de la lectura completa).

**AC-2 — La lectura de las 49 páginas queda guardada**
- **Dado** el entorno aparte y el PDF de Sanidad con la huella de `SOURCES.md`
- **Cuando** se lanza el script de lectura
- **Entonces** queda un JSON con las 49 páginas, cada una con su número, su capa de texto, el Markdown de
  PaddleOCR-VL y sus segundos, y en la cabecera el PDF, la fecha, el equipo, el modelo y la carga
- **Y** `python -m json.tool` lo valida y TRAVEL-015 lo convierte sin `missing_reading`
- **Hecho el 2026-12-03** en la GPU: 49 páginas en 497 s (483 s de PaddleOCR-VL, 9,8 s por página de media, entre
  0,7 y 14,9 s), carga 9,4 s, pico de VRAM 3.544 MiB. JSON de 125 KB; `json.tool` OK. `python -m rag.conversion`:
  43 convertidos, 0 fallidos (antes, 42 y Sanidad con `missing_reading`). Test del formato:
  `rag/tests/test_rag_paddleocr_reading.py::test_saved_reading_has_every_page_and_converts`.

**AC-3 — La muestra revisada no tiene texto inventado**
- **Dado** el Markdown de las páginas 7, 19, 34 y 41 (con tablas) y de una página de solo texto
- **Cuando** Mario lo revisa frente a la imagen de cada página
- **Entonces** no hay palabras ni cifras que no estén en la página, las tablas salen como tablas y el orden de
  lectura es el de la página; lo que falle queda anotado en el ticket
- **Revisión del 2026-12-03** (Claude, frente a la imagen; Mario la acepta así, con los errores anotados). El orden
  de lectura es el de la página, títulos y listas salen como tales y no hay párrafos inventados. Fallos:
  - Comprobados con la imagen: p. 7, frase repetida («…es la La función de los Centros de V información…») y la URL
    sin puntos (`wwwsanidad.gobes`); p. 30, «pneumonia» (es «neumonía»), «escalofrios» y **«H5NI» (es H5N1)**; p. 31,
    «I'5-2 metros» (es 1'5-2) y «alcoholicas»; p. 5, el índice sin sus números de página; p. 19, la leyenda del mapa
    de la rabia sin leer (sí su pie).
  - Vistos al comparar con la capa de texto: «concomitantte» (p. 9), «sarpulido» y «dosíns»/«dosón» (p. 13),
    «hepatttis» (p. 17), «quimioprolíactico» y «paludica» (p. 24), «applicable» (p. 29), «diarreia» (p. 38),
    «ndietilmoluamida» (p. 41), «manifestan» (p. 46), «cviis» y «centrosvacuum» (p. 47); en la p. 4, el NIPO y el
    depósito legal con letras por cifras (sus cifras quedan «SIN COMPROBAR» en la marca de página).
  - Tablas: el PDF solo tiene una (el índice de la p. 5, `find_tables` de PyMuPDF), no 17 como decía el contexto;
    PaddleOCR-VL no saca ninguna tabla HTML en todo el documento.
  - A 200 ppp (prueba en 11 páginas) solo se arreglan 3 de estos errores y aparece otro («aconseljable»); a 300 ppp
    no cabe en la GPU. Se queda a 150 ppp, como en clase: la causa es el modelo (0,9B), no la resolución.
  - **Corregidos a mano el 2026-12-03** (decidido con Mario): los errores de letras de arriba, más «C MINISTERIO» (©),
    la URL de la p. 6 y la cabecera lateral «LA SALUD TAMBIEN VIAJA» sin tilde (p. 6–48), en `vl.markdown` de la
    lectura guardada, cada uno comprobado con la capa de texto o con la imagen. La lista va en la cabecera del JSON
    (`correcciones`: páginas, leído, corregido y con qué se comprobó); si se vuelve a leer con PaddleOCR, hay que
    volver a aplicarla. Las omisiones (números del índice de la p. 5, leyenda del mapa de la p. 19) se aceptan
    sin corregir (decidido con Mario el 2026-12-04): son mínimas y no importan para el proyecto; corregirlas queda
    como opcional. Las páginas siguen «sin revisar»: solo se han corregido los errores encontrados.

### Casos límite

**AC-4 — Las páginas sin texto no se rellenan**
- **Dado** las páginas 1–3 (portada, página en blanco y portada)
- **Cuando** se revisa su lectura
- **Entonces** la 2 sale vacía y la 1 y la 3 solo con el texto visible de la portada
- **Comprobado el 2026-12-03**: la 2 sale vacía; la 1 con el título, «Nuestra salud también viaja» y «MINISTERIO DE
  SANIDAD»; la 3, con el título y «Nuestra salud también viaja». Sin nada inventado (se omiten los textos pequeños del
  sello y del logo).

### Errores

**AC-5 — El script no lee un PDF que no es el de `SOURCES.md`**
- **Dado** un PDF de Sanidad cuya huella no es la de su fila de `SOURCES.md`
- **Cuando** se lanza el script
- **Entonces** termina con un mensaje que lo dice y no escribe ni cambia el JSON guardado
- Test: `rag/tests/test_rag_paddleocr_reading.py::test_pdf_not_matching_sources_is_not_read`

### No funcionales

**AC-6 — El workspace no cambia**
- **Dado** el entorno aparte creado y el JSON guardado
- **Cuando** se mira el workspace con `git diff -- uv.lock '*/pyproject.toml'`
- **Entonces** no hay cambios: PaddleOCR no entra en el uv workspace
- Comprobado el 2026-12-03, con `.venv-ocr` instalado y el JSON guardado: sin cambios.

## Definición de hecho

- [x] Cada AC comprobado con la revisión o el comando que dice
- [x] Toda la suite del proyecto en verde (`uv run pytest`): 505 passed
- [x] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde (el script incluido)
- [x] `rag/AGENTS.md` (cómo crear el entorno y relanzar la lectura) y la fila de `docs/AGENTS.md` actualizados
- [x] Commits sin atribución a la IA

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
