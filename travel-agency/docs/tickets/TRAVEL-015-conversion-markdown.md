# TRAVEL-015 · Convertir el corpus del RAG a Markdown con metadata

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones, y
> también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los comentarios, la
> documentación y el texto que lee el modelo van en castellano. Las claves del front matter (`source`, `method`…)
> también van en inglés: las lee el código de la fase 8.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`, `contracts/`) |
| Estado | Hecho (2026-12-04): 20 criterios en verde (AC-15 a AC-20, tras la revisión del código); corpus real convertido (43/43, Sanidad con TRAVEL-016); muestra revisada con Mario |
| Creado | 2026-12-02 (borrador) · criterios el 2026-12-03 |
| Etiquetas | rag, fase-4, conversión, corpus, observabilidad |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** que cada documento del corpus (PDF, HTML y Markdown) esté en
Markdown con el mismo contenido que el original, con los datos de su fuente arriba y la página marcada, **para** que
la fase 8 lo trocee, lo indexe y pueda citar documento y página sin perder ni inventar texto.

## Contexto

La fase 3 dejó el corpus en `rag/corpus/` con los originales sin tocar y `SOURCES.md` (huella, URL y licencia por
archivo). `rag/conversion/` y `rag/markdown/` existen vacías. `PROYECTO.md` §10 pide para la fase 4 un «corpus
homogéneo», eventos `ConversionMetrics` (§8: un evento por documento y un resumen del lote) y la revisión de una
muestra. §4 («De original a Markdown») pide que cada `.md` empiece con una cabecera con `fuente`, `url` y `licencia`
y la página de cada bloque, para poder citar.

**Medido en el corpus real (2026-12-03):**

| Documentos | Qué tienen | Lector elegido |
|---|---|---|
| `leyes/` (4 PDF, 152 páginas) | Capa de texto limpia con PyMuPDF; 1 tabla en total (Directiva, p. 32) | PyMuPDF (capa de texto) |
| `salud/sanidad_…_2025.pdf` (49 páginas) | Folleto maquetado; la capa de texto está **rota** (frases duplicadas, palabras partidas, letras perdidas, títulos al final); tablas en 17 páginas; páginas 1–3 sin texto (portada, página en blanco, portada) | Lectura guardada de PaddleOCR-VL-1.6 (TRAVEL-016) |
| 12 HTML (EASA, AESA, Exteriores, Tu Europa) | Entre el 10 % y el 90 % de las palabras son menú del sitio; el `<main>` contiene el documento | MarkItDown sobre el `<main>` |
| `empresa/` (26 Markdown) | Propios, con su cabecera `Documento … · Versión … · Vigente desde …` | Copia |
| `general/tabiji/` (Parquet) | Registros, no documentos | No pasa por esta fase (lector propio en la fase 8) |

MarkItDown se probó con los PDF de EUR-Lex y **pega las palabras** (`REGLAMENTO(CE)No261/2004DELPARLAMENTO`) y no
marca las páginas. Por eso no se usa en los PDF.

**Metadata acordada** (ejemplo de una ley):

```markdown
---
source: leyes/reglamento_ce_261_2004.pdf
title: Reglamento (CE) n.º 261/2004, derechos de los pasajeros aéreos (DOUE L 46/1, 17.2.2004)
url: https://eur-lex.europa.eu/legal-content/ES/TXT/PDF/?uri=CELEX:32004R0261
license: Reutilización libre UE (Decisión 2011/833/UE)
folder: leyes
official: true
sha256: 567149ba…
method: text
pages: 7
reviewed: true
---
<!-- página 1 -->
I
(Actos cuya publicación es una condición para su aplicabilidad)
…
```

Una página leída por PaddleOCR-VL lleva la comprobación en su marca, como el campo `lectura` de las fichas de clase:
`<!-- página 34 · PaddleOCR-VL-1.6 · sin revisar · 3/3 cifras en la capa de texto -->`, y el documento,
`reviewed: false` y `empty_pages: [1, 2, 3]`. En `empresa/` se añade el bloque y el cuerpo queda idéntico; código,
versión y vigencia los lee la fase 8 de su cabecera, como `leer_md` de `S2/10_corpus.py`. Sección, artículo y
fragmento son la ficha de cada trozo: se montan al trocear, en la fase 8.

**Referencias leídas:**
- `travel-agency/AGENTS.md` (fila 4), `PROYECTO.md` §4 («De original a Markdown»), §8 (`ConversionMetrics`, eventos
  fuera de la API), §9 (revisión de una muestra), §10 (fase 4 y decisión pendiente 2), `rag/AGENTS.md`,
  `rag/corpus/SOURCES.md`, `contracts/AGENTS.md` (contratos pendientes).
- `Skills-mario/any-to-any/`: `SKILL.md`, `scripts/convert_docs.py` (`markitdown_text`, `clean_markitdown`,
  `second_reader` con pypdf y BeautifulSoup, `compare_second` → `OMITIDO?`/`AÑADIDO?`, `estado.json`),
  `scripts/inventory.py` (`MIN_PAGE_CHARS = 25`, `textless_pages`, `scanned`), `scripts/check_markdown.py`,
  `references/errores_conocidos.md` (ligaduras, palabras partidas).
- `06_mcp/03-skills/img-to-text/SKILL.md` (reglas: no inventar, `[ilegible]`).
- Tema 7 S3: `practica/sesion_3/08_leer_documentos.py` (cuatro lectores; `leer_texto` con PyMuPDF; `--guardar` con
  la lectura de PaddleOCR en JSON; lo demás funciona con lo guardado), `asistente/lectura.py` (`limpiar_markdown`,
  `tabla_a_texto`, `comprobar_con_capa`, `resumen_revision`, campo `lectura` «sin revisar»),
  `requirements_ocr.txt` (entorno aparte).
- Tema 7 S2: `practica/sesion_2/10_corpus.py` (`leer_pdf` página a página con PyMuPDF y la página en cada fragmento;
  `ruido_pdf` y `unir_lineas` al trocear; `leer_md`).

**Desvíos respecto al patrón de clase:**
- **Sin PaddleOCR en leyes ni HTML**: `PROYECTO.md` §10 lo da por hecho, pero solo la guía de Sanidad lo necesita. Su
  lectura va en TRAVEL-016; aquí se usa la lectura guardada, como `lectura.py` con las salidas de `08 --guardar`.
- **PaddleOCR-VL-1.6 y no PP-StructureV3** (`PROYECTO.md` §5): es el que se midió en clase.
- **MarkItDown solo sobre el `<main>`** de cada HTML (any-to-any convierte el archivo entero). El precedente es
  `ruido_pdf` de clase, que quita logotipo, banda y pie. Decisión pendiente 2 de `PROYECTO.md` resuelta: MarkItDown
  para HTML.
- **Front matter YAML y marcas `<!-- página N -->`**: no hay modelo en el repo. Se toma el estilo de comentarios
  invisibles de any-to-any.
- **`empresa/` con front matter**: la copia no es idéntica byte a byte; lo es el cuerpo.
- **Sin el retoque a mano de `final.md`** de any-to-any: la conversión es automática y se revisa una muestra.
- **Cabeceras y pies de los PDF se quedan** en el Markdown (mismo contenido); se quitan al trocear en la fase 8, donde
  clase los quita (`ruido_pdf` dentro de `leer_pdf`).
- **Dependencias nuevas** en `rag/`: `pymupdf` (AGPL-3.0, open source; el lector de clase), `markitdown` y `pypdf`
  (segundo lector de any-to-any).
- **`ConversionMetrics` con nombres en inglés** (`PROYECTO.md` §8 los da en castellano y dice que se pasan al
  implementar) y con los recuentos del segundo lector, que §8 no tenía.
- **Lecturas guardadas en la misma ruta que el corpus** (`readings/salud/<nombre>.json`; AC-16, tras la revisión del
  2026-12-03): en clase la carpeta es plana, por alias (`documentos/informe.json`), y no contempla dos documentos con
  el mismo nombre.
- **Lectura incompleta = fallo `incomplete_reading`** (AC-18): en clase `08 --guardar` guarda solo las páginas que se
  piden y `lectura.py` no comprueba que estén todas; aquí la guía tiene que entrar entera en el RAG.

## Alcance

**Dentro**
- Un comando que convierte todo el corpus (salvo tabiji) de `rag/corpus/` a `rag/markdown/<carpeta>/<nombre>.md`.
- Leyes con PyMuPDF, HTML con MarkItDown sobre el `<main>`, `empresa/` copiado y Sanidad desde su lectura guardada.
- Front matter desde `SOURCES.md` y marca por página en los PDF.
- Segundo lector (pypdf, BeautifulSoup) y aviso de texto omitido o añadido, y de páginas sin texto.
- `ConversionMetrics` en `contracts/` (registrado en `METRICS_TYPES`), un evento por documento y un resumen del lote.
- Reglas de git de `rag/markdown/` (decidido con Mario el 2026-12-03): todo va a git salvo los `.md` de
  `seguridad/aesa/` y `seguridad/exteriores/`, de uso privado (el repo es público). El de Sanidad sí va: su original
  estaba fuera solo por pesar más de 10 MB y su licencia permite reutilizarlo.
- Revisión de una muestra del resultado (Definición de hecho).

**Fuera**
- Leer Sanidad con PaddleOCR-VL, medir la GPU y guardar la lectura: **TRAVEL-016**. Los tests usan una lectura
  pequeña de prueba con el mismo formato.
- tabiji (lector propio en la fase 8).
- Trocear, ficha por fragmento, quitar cabeceras y pies, indexar y buscar (fase 8).
- Sacar a la metadata código, versión y vigencia de `empresa/` (la fase 8 los lee de la cabecera).

## Criterios de aceptación

### Camino feliz

**AC-1 — Una ley en PDF queda en Markdown con su capa de texto y sus páginas marcadas**
- **Dado** un PDF de `leyes/` con capa de texto
- **Cuando** se convierte el corpus
- **Entonces** `rag/markdown/leyes/<nombre>.md` tiene las mismas palabras, en el mismo orden, que la capa de texto del
  PDF
- **Y** cada página empieza con `<!-- página N -->`, de 1 al número de páginas, y el front matter dice
  `method: text`, `pages: <n>` y `reviewed: true`

**AC-2 — Un HTML queda en Markdown solo con el contenido de su `<main>`**
- **Dado** un HTML de `rag/corpus/` con menú del sitio fuera del `<main>`
- **Cuando** se convierte
- **Entonces** el `.md` contiene el texto del `<main>` y ninguna entrada del menú que está fuera de él
- **Y** el front matter dice `method: html`

**AC-3 — Un documento de `empresa/` conserva su cuerpo idéntico**
- **Dado** un Markdown de `rag/corpus/empresa/`
- **Cuando** se convierte
- **Entonces** su `.md` en `rag/markdown/empresa/` es el front matter seguido del original byte a byte
- **Y** el front matter dice `method: copy` y `reviewed: true`

**AC-4 — Un PDF leído con PaddleOCR-VL se monta desde su lectura guardada, «sin revisar»**
- **Dado** un PDF marcado para leer con PaddleOCR-VL y su lectura guardada (Markdown y capa de texto por página)
- **Cuando** se convierte
- **Entonces** cada página lleva su marca con el lector, «sin revisar» y cuántas cifras están en la capa de texto,
  nombrando las que no (como `comprobar_con_capa` de clase)
- **Y** las tablas HTML de la lectura salen como filas `| a | b |` y el front matter dice `method: paddleocr-vl` y
  `reviewed: false`

**AC-5 — El front matter lleva los datos de la fuente tal como están en `SOURCES.md`**
- **Dado** un documento con su fila en `SOURCES.md`
- **Cuando** se convierte
- **Entonces** su front matter lleva `source`, `title`, `url`, `license`, `folder` y `sha256` con los valores de esa
  fila, y `official` (`true` salvo en `empresa/`)
- **Y** en `empresa/`, donde la fila tiene `—` en URL y huella, `url` y `sha256` no aparecen

**AC-6 — Cada documento deja su evento y el lote, su resumen**
- **Dado** un corpus con documentos de los cuatro métodos
- **Cuando** se convierte y se leen los eventos de `logs/conversion/` (`Component.conversion`)
- **Entonces** hay un evento `ConversionMetrics` por documento con archivo, formato, método, páginas, ms por página,
  caracteres de salida, tablas, páginas vacías y palabras omitidas y añadidas según el segundo lector
- **Y** un resumen del lote con documentos convertidos, fallidos (con su motivo) y con avisos

### Casos límite

**AC-7 — Una página sin texto se avisa y no se rellena**
- **Dado** un PDF con una página con menos de 25 caracteres de texto (Sanidad, páginas 1–3)
- **Cuando** se convierte
- **Entonces** su marca `<!-- página N -->` sigue sin texto debajo, el front matter la lista en `empty_pages`
- **Y** su evento cuenta esas páginas en páginas vacías y lo avisa con el número de cada una

**AC-8 — El segundo lector avisa de texto perdido o añadido**
- **Dado** un PDF o HTML cuyo Markdown no tiene una palabra que el segundo lector (pypdf, BeautifulSoup sobre el
  `<main>`) sí ve, o al revés
- **Cuando** se convierte
- **Entonces** su evento cuenta las palabras omitidas y añadidas y nombra las primeras
- **Y** el documento se convierte igualmente (es un aviso, no un fallo)

**AC-9 — tabiji no se convierte**
- **Dado** el corpus completo
- **Cuando** se convierte
- **Entonces** `rag/markdown/` no tiene nada de `general/` y el resumen no lo cuenta como fallido

### Errores

**AC-10 — Un original sin fila o con otra huella no se convierte**
- **Dado** un original sin fila en `SOURCES.md`, u otro cuya huella SHA-256 no es la de su fila
- **Cuando** se convierte el corpus
- **Entonces** el resumen lo cuenta como fallido con el motivo `not_in_sources` o `sha256_mismatch`
- **Y** el resto del corpus se convierte y no queda `.md` de ese original

**AC-11 — Un documento que no se puede leer no para el lote**
- **Dado** un PDF o HTML dañado
- **Cuando** se convierte el corpus
- **Entonces** el resumen lo cuenta como fallido con el motivo `unreadable` y el error
- **Y** no queda un `.md` a medias de ese documento y el resto se convierte

**AC-12 — Un PDF para PaddleOCR sin lectura guardada falla, no cae a la capa de texto**
- **Dado** un PDF marcado para leer con PaddleOCR-VL sin lectura guardada
- **Cuando** se convierte el corpus
- **Entonces** el resumen lo cuenta como fallido con el motivo `missing_reading` y el comando que la genera
  (TRAVEL-016)
- **Y** no se escribe su `.md` desde la capa de texto

### No funcionales

**AC-13 — Sin PaddleOCR, sin GPU y sin red**
- **Dado** el entorno del workspace (`uv sync`), sin PaddleOCR ni GPU y sin red
- **Cuando** se lanzan el comando de conversión y los tests de `rag/`
- **Entonces** terminan sin errores (los tests, con PDF, HTML y lectura guardada pequeños de `fixtures/`)

**AC-14 — Los originales no cambian y lo de uso privado no va a git**
- **Dado** el corpus convertido
- **Cuando** se comprueba con `sha256sum -c` (comando de `rag/AGENTS.md`) y con `git check-ignore`
- **Entonces** todas las huellas siguen OK
- **Y** los `.md` de `seguridad/aesa/` y `seguridad/exteriores/` están ignorados por git, y los demás (Sanidad
  incluido) no

### Añadidos tras la revisión del código (2026-12-03)

**AC-15 — Si el segundo lector falla, se avisa y el lote sigue**
- **Dado** un PDF que PyMuPDF lee y el segundo lector (pypdf) no puede abrir
- **Cuando** se convierte el corpus
- **Entonces** el documento se convierte igual, con el aviso «el segundo lector falló: …» y sin palabras omitidas ni
  añadidas en su evento
- **Y** el resto del corpus se convierte (como `second_reader` de `convert_docs.py`: es solo un control)

**AC-16 — Cada PDF de PaddleOCR se monta desde su propia lectura**
- **Dados** dos PDF con el mismo nombre en carpetas distintas, los dos marcados para PaddleOCR-VL, cada uno con su
  lectura guardada
- **Cuando** se convierte el corpus
- **Entonces** el cuerpo de cada `.md` sale de su lectura, que está en la misma ruta que el PDF dentro de la carpeta
  de lecturas, con `.json`

**AC-17 — Un documento que ahora falla no deja su `.md` anterior**
- **Dado** un documento convertido en una ejecución anterior
- **Cuando** se vuelve a convertir y ahora falla (p. ej. su original ya no cuadra con `SOURCES.md`)
- **Entonces** el resumen lo cuenta como fallido y su `.md` anterior ya no está en la carpeta de salida (como
  `process_unit` de `convert_docs.py`, que borra las salidas antes de volver a convertir)

**AC-18 — Una lectura guardada a la que le faltan páginas falla**
- **Dado** un PDF de PaddleOCR-VL cuya lectura guardada no tiene todas sus páginas
- **Cuando** se convierte el corpus
- **Entonces** el resumen lo cuenta como fallido con el motivo `incomplete_reading` y las páginas que faltan
- **Y** no se escribe su `.md` y el resto del corpus se convierte

**AC-19 — Nunca queda un `.md` cortado**
- **Dado** un fallo al escribir un `.md` (p. ej. el disco lleno a mitad de escritura)
- **Cuando** se convierte el corpus
- **Entonces** no queda en la carpeta de salida ningún `.md` cortado con el nombre del documento (se escribe primero
  en `.tmp` y después se renombra, como `_write_json` de `database/schema.py`)

**AC-20 — La extensión no distingue mayúsculas, y `.htm` y `.xhtml` son HTML**
- **Dado** un HTML guardado como `.HTM` (o `.htm`, `.xhtml`) con su `<main>`
- **Cuando** se convierte el corpus
- **Entonces** se convierte como HTML (solo su `<main>`), igual que un `.html` (como `second_reader` de
  `convert_docs.py`)

## Definición de hecho

- [x] Cada AC cubierto por un test en verde (AC-14, con los comandos que dice): 25 tests en `rag/tests/test_rag_conversion.py`
- [x] Toda la suite del proyecto en verde (`uv run pytest`): 503 passed
- [x] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde
- [x] Corpus real convertido (con la lectura de TRAVEL-016 para Sanidad, o fallido `missing_reading` si aún no está):
      42 convertidos, 1 fallido (Sanidad, `missing_reading`), 12 con avisos (los esperados, en `rag/AGENTS.md`)
- [x] Revisión de una muestra con Mario (`PROYECTO.md` §9), el 2026-12-04, frente al original (títulos, tablas,
      páginas vacías, texto perdido):
      - **Leyes** (las 4; en detalle el 261/2004): 0 páginas distintas de la capa de texto, páginas que cuadran
        (7, 33, 8 y 104), ninguna vacía. Sin títulos `#` («Artículo 7» es una línea de texto, como en clase) y sin
        tablas (las 2 que `find_tables` ve en el 2027/97 son el maquetado de los considerandos).
      - **Sanidad**: revisada en TRAVEL-016 (AC-3), con sus errores de letras corregidos y las omisiones aceptadas.
      - **HTML** (los 11: Tu Europa, EASA, AESA, Exteriores): títulos con su jerarquía, sin tablas en el original,
        ninguna palabra del `<main>` perdida (las que salían en el recuento eran palabras partidas por negritas o
        capitulares, enteras en el Markdown).
      - **`empresa/`** (los 26): texto idéntico al original; las tablas (p. ej. penalizaciones de cancelación) bien.
      - **Aceptado y se trata al trocear en la fase 8** (decidido con Mario): las palabras partidas con guion al
        final de línea en las leyes («pasa-/jeros»: 89 en el 261/2004, 26 en el 2027/97), como en clase; y los
        restos de página de los HTML: «Compartir esta página» y «Elegir país Abrir Cerrar» (Tu Europa), «Más
        información» con noticias del ministerio (Exteriores), «¿No encuentras lo que buscas? / Contacta» (AESA) y
        el icono `<!-- imagen: Se abre en ventana nueva -->` dentro de los enlaces (Exteriores).
- [x] `rag/AGENTS.md`, `contracts/AGENTS.md`, `AGENTS.md` raíz (fila 4 y contratos pendientes) y la fila de
      `docs/AGENTS.md` actualizados; decisión pendiente 2 de `PROYECTO.md` marcada como resuelta
- [x] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- Los nombres de los métodos (`text`, `html`, `copy`, `paddleocr-vl`) y de los motivos (`not_in_sources`,
  `sha256_mismatch`, `unreadable`, `missing_reading`) son propuestas; se pueden cambiar en `tdd` antes del primer test.
- Qué PDF van por PaddleOCR-VL lo dice una lista en la configuración (hoy, solo Sanidad), no una regla automática:
  la capa de texto de Sanidad existe pero está rota, y eso no lo detecta un recuento de caracteres.
- La lectura guardada tiene el formato de `08 --guardar` (por página: `n`, `capa_texto`, `vl.markdown`,
  `vl.segundos`; y `modelos`, `equipo`, `fecha`). TRAVEL-016 la genera con ese formato.
- Las tablas de PaddleOCR-VL se pasan a filas `| a | b |` con `tabla_a_texto` de clase (sin fila separadora
  Markdown), como en `lectura.py`.
- `official: false` solo en `empresa/`; tabiji (también no oficial) no pasa por esta fase.

**Preguntas abiertas**
- Ninguna. La revisión de la muestra (2026-12-04) confirmó que los restos del `<main>` y los guiones de fin de
  línea de las leyes no se tratan aquí: se filtran o se unen al trocear en la fase 8 (lista en la Definición de
  hecho y en `rag/AGENTS.md`).
