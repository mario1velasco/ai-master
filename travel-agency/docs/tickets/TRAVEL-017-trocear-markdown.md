# TRAVEL-017 · Trocear el Markdown del corpus en fragmentos con su ficha

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones, y
> también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los comentarios, la
> documentación y el texto que lee el modelo van en castellano. Los campos de la ficha (`source`, `section`,
> `superseded_by`…) también van en inglés: los leen la búsqueda (TRAVEL-019) y la tool (TRAVEL-021).

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`) |
| Estado | Hecho (2026-12-04): 15 criterios, 14 con tests (25: 3 del cierre tras `simplify` y 8 de la revisión de código) y el AC-15 con `git check-ignore`; corpus real troceado (754 fragmentos) |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, chunking, corpus |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** que el Markdown de la fase 4 quede partido en fragmentos
limpios, cada uno con su ficha (documento, sección o página, versión, estado y cita), **para** que la búsqueda
(TRAVEL-019) indexe trozos que se entienden solos y el asistente pueda citar documento y página sin confundir una
política vigente con una sustituida.

## Contexto

La fase 4 (TRAVEL-015 y TRAVEL-016) dejó los 43 documentos del corpus en `rag/markdown/<carpeta>/<nombre>.md`, con
front matter (`source`, `title`, `url`, `license`, `folder`, `official`, `reviewed`…) y, en los PDF, una marca
`<!-- página N -->` por página. En la revisión de la muestra (2026-12-04) se decidió tratar aquí, al trocear, lo que
la conversión deja a propósito: las palabras partidas con guion de las leyes y los restos de página de los HTML
(lista en `rag/AGENTS.md`). Las cabeceras y pies repetidos de los PDF también siguen en el Markdown: clase los quita al
trocear (`ruido_pdf` dentro de `leer_pdf`).

Es la primera de las cinco partes de la fase 8 (decidido con Mario el 2026-12-04): **017 trocear** → 018 tabiji →
019 índice y `rag.search()` → 020 evaluación → 021 tool `search_documents`. Resuelve la decisión pendiente 1 de
`PROYECTO.md` (chunking).

**Medido en el Markdown real (2026-12-04):**

| Documentos | Estructura | Ruido que se repite |
|---|---|---|
| `leyes/` (4, 152 páginas) | Sin títulos `#`; «Artículo 7» es una línea de texto. Palabras partidas con guion: 89 en el 261/2004, 26 en el 2027/97 | DOUE: «ES», «L 46/2», «Diario Oficial de la Unión Europea»; BOE (RDL 1/2007, 104 págs.): «BOLETÍN OFICIAL DEL ESTADO», «LEGISLACIÓN CONSOLIDADA», «Página N»; 2027/97: «1997R2027 — ES — 30.05.2002 — 001.001 — N» |
| Sanidad (49 páginas, PaddleOCR-VL) | 79 títulos `##`, que repiten el apartado en cada página («Antes del viaje») | Cabecera lateral «LA SALUD TAMBIÉN VIAJA» en 44 páginas |
| HTML (11) | Varios niveles: Exteriores, 1 `#` + 2 `##` + 7 `###` (Documentación, Seguridad, Sanidad…); Tu Europa, hasta `#####` | Tu Europa: «Compartir esta página» y redes, «Elegir país Abrir Cerrar»; Exteriores: «Más información» con noticias del ministerio, icono `<!-- imagen: Se abre en ventana nueva -->`; AESA: «¿No encuentras lo que buscas? / Contacta» |
| `empresa/` (26) | `#` título, cabecera `Documento POL-CAN-2025-02 · Versión 2 · Vigente desde 01/03/2025` · `Responsable: …`, secciones `##` | — |

La política de cancelación v2 (`empresa/politicas/cancelacion_reembolsos.md`) dice «Este documento sustituye a
POL-CAN-2023-01»; la v1 está en `empresa/politicas/historico/` (el caso «versión derogada»).

**Referencias leídas:**
- `travel-agency/AGENTS.md` (fila 8 y contratos pendientes), `PROYECTO.md` §4 («Arquitectura del RAG», chunking
  pendiente), §8 (eventos fuera de la API: el troceo no tiene evento propio), §10 (fase 8 y decisión pendiente 1),
  `rag/AGENTS.md` (lista para la fase 8), TRAVEL-015 (front matter y marcas de página).
- Tema 7 S2: `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/10_corpus.py` entero: `leer_md`
  (secciones por `## `, cabecera solo si tiene 25 palabras o más, ficha de la cabecera con código, fecha, estado y
  responsable), `leer_pdf` (una página = unidad, `limpiar` + `ruido_pdf`, `unir_lineas`), `partir` (`MAX_PALABRAS =
  320`, por saltos de línea, sin partir una línea larga), `construir` (`cita`, regla «sustituye a X» con
  `sustituido_por`, `sustitucion_deducida_de` y `sustitucion_mencion`, `id` por posición, `texto_indexado` con
  cabecera de contexto) y la salida `rag/corpus.jsonl`.
- Tema 7 S2: `11_indice.py` y `12_buscar.py` (qué campos de la ficha usan el índice y la búsqueda: `cita`, `estado`,
  `sustituido_por`, `texto_indexado`); tema 7 S3: `09_indice_junio.py` (ampliar conservando ids) y `asistente/lectura.py`
  (campo `lectura` «sin revisar»).
- Tema 5: `05_rag_langchain/clases/03-recuper-info-2/` (BM25, RRF, reranker), `04-indexacion-busq-efic/` (FAISS
  `IndexFlatIP`) y `07-RAG/src/umbra/` (`retrieval/hybrid.py`, `domain/models.py`): no trocean; se leen para que la
  ficha sirva a TRAVEL-019.

**Desvíos respecto al patrón de clase:**
- **Se corta por títulos `#`, `##` y `###`**, no solo por `## ` (decidido con Mario el 2026-12-04): los HTML usan
  varios niveles y con `## ` Exteriores saldría como una sección de 3.800 palabras sin el nombre de su apartado. La
  sección es la ruta de títulos («Francia › Seguridad»). Los PDF siguen por página, como en clase.
- **Se unen las palabras partidas con guion** al final de línea (decidido en la revisión de la muestra de TRAVEL-015):
  `unir_lineas` de clase une la línea, pero dejaría «pasa- jeros».
- **Reglas de ruido y de restos de nuestros documentos**: `ruido_pdf` de clase lleva las de DropLab (logotipo, banda,
  pie); aquí, las del DOUE, el BOE, el 2027/97 y Sanidad, y una lista de restos por sitio para los HTML.
- **Se lee el Markdown de la fase 4**, no el PDF: la página sale de `<!-- página N -->` y la ficha del documento, del
  front matter.
- **Sin las vistas con `rich`** (`--trocear`, `--ver`, `--html`) ni la llamada transcrita (no hay en el proyecto).
- **Escritura atómica** del JSONL (`.tmp` y luego `replace`, con `write_markdown` de TRAVEL-015).
- **Una página de PDF sin texto, o solo con ruido, no da fragmento** (AC-10): clase no tenía ninguna.
- **La ruta de títulos se lleva con su nivel** (cierre): un `###` sin `##` encima sale solo, no colgado del `###`
  anterior (FAQ de Tu Europa, Dangerous Goods de EASA).
- **Se quitan los caracteres invisibles de formato** (categoría Unicode «Cf»: los U+200B de Exteriores dentro de
  las palabras), con el filtro por categoría de `normalizar()` de `12_buscar.py`, después de unir los guiones.
- **La cabecera de menos de 25 palabras se descarta en todos los Markdown, como en clase**: en los ciclos se
  limitó a `empresa/`; en el cierre se volvió a la regla de clase (se van los 7 banners de Exteriores).

## Alcance

**Dentro**
- Un comando que trocea todo `rag/markdown/` y escribe `rag/chunks/chunks.jsonl`, un fragmento por línea.
- Leyes y Sanidad por página; HTML y `empresa/` por títulos hasta `###`; `partir` a 320 palabras.
- Ficha por fragmento desde el front matter (y, en `empresa/`, desde su cabecera) con la cita.
- Regla «sustituye a» y versión en la clave.
- Limpieza: líneas y guiones de los PDF, ruido de cabeceras y pies, restos de los HTML.
- `rag/chunks/` en `.gitignore`.

**Fuera**
- tabiji (TRAVEL-018).
- Vectores, índice FAISS, BM25, RRF, reranker y `rag.search()` (TRAVEL-019); contratos `RagHit` / `RagResult`.
- Evaluación de la recuperación, Hit@k (TRAVEL-020).
- La tool `search_documents`, las guardas y los casos dorados (TRAVEL-021).
- Eventos de telemetría del troceo (`PROYECTO.md` §8 no los pide).

## Criterios de aceptación

### Camino feliz

**AC-1 — El comando trocea todo el corpus en un JSONL con la ficha de cada fragmento**
- **Dado** `rag/markdown/` con los 43 documentos de la fase 4
- **Cuando** se lanza `python -m rag.chunking`
- **Entonces** `rag/chunks/chunks.jsonl` tiene un fragmento por línea con `id`, `source`, `folder`, `title`, `url`,
  `license`, `official`, `section`, `page`, `reviewed`, `citation`, `text` e `indexed_text`
- **Y** cada uno de los 43 documentos aporta al menos un fragmento
- **Y** el comando dice cuántos documentos y fragmentos ha escrito

**AC-2 — Leyes y Sanidad se trocean por página, con la página en la cita**
- **Dado** el Markdown del Reglamento 261/2004 (7 páginas)
- **Cuando** se trocea
- **Entonces** cada fragmento lleva su `page` (de 1 a 7) y la cita «reglamento_ce_261_2004.pdf · pág. N»
- **Y** una página de más de 320 palabras sale en varios fragmentos de la misma página, partidos por líneas, con la
  sección marcada «(2)», «(3)»…

**AC-3 — HTML y `empresa/` se cortan por títulos hasta `###`, con la ruta de títulos como sección**
- **Dado** el Markdown de Exteriores (Francia), con «# Detalle recomendaciones de viaje», «## Francia» y
  «### Seguridad» debajo
- **Cuando** se trocea
- **Entonces** el texto del apartado de seguridad sale con `section` «Francia › Seguridad» (la ruta empieza en el
  `##`: el `#` es el título de la página) y la cita «exteriores_francia.html · Francia › Seguridad»
- **Y** el texto entre el `#` y el primer `##` es la cabecera del documento, como en clase (AC-10)
- **Y** un título `####` o más pequeño no corta: su texto sigue en la sección de su `###`
- **Y** una sección de más de 320 palabras sale en varios fragmentos, partidos por líneas
- **Y** si la página salta del `#` al `###` sin `##` (FAQ de Tu Europa, Dangerous Goods de EASA), cada `###` sale
  solo, sin el `###` anterior como padre («E-cigarettes», no «Lithium batteries › E-cigarettes»; añadido en el
  cierre tras `simplify`, 2026-12-04)

**AC-4 — El texto que se indexa empieza con una cabecera de contexto**
- **Dado** un fragmento de la página 5 del Reglamento 261/2004
- **Cuando** se trocea
- **Entonces** su `indexed_text` empieza con una línea con el título del documento y la página o sección, y debajo
  va su `text`

**AC-5 — Los fragmentos de `empresa/` llevan código, versión, vigencia y responsable de su cabecera**
- **Dado** `empresa/politicas/cancelacion_reembolsos.md` («Documento POL-CAN-2025-02 · Versión 2 · Vigente desde
  01/03/2025», «Responsable: Atención al cliente»)
- **Cuando** se trocea
- **Entonces** sus fragmentos llevan `code` «POL-CAN-2025-02», `version` «2», `valid_from` «01/03/2025» y `owner`
  «Atención al cliente»
- **Y** la clave del documento incluye la versión: los de la v1 («POL-CAN-2023-01», versión 1) no comparten clave
  con los de la v2

**AC-6 — Lo que otro documento «sustituye» sale como sustituido, con la evidencia**
- **Dado** la v2 de la política de cancelación, que dice «Este documento sustituye a POL-CAN-2023-01», y la v1 en
  `historico/`
- **Cuando** se trocea
- **Entonces** los fragmentos de la v1 llevan `status` «sustituido» y `superseded_by` «POL-CAN-2025-02»
- **Y** llevan la cita del fragmento de la v2 donde lo dice y la frase que disparó la regla
- **Y** los fragmentos de la v2 llevan `status` «vigente»
- **Y** en `empresa/`, la cabecera del texto indexado lleva entre paréntesis código y versión, estado y fecha, como
  en clase: «… (POL-CAN-2023-01 v1, sustituido, 01/09/2023) · Cancelación de un paquete» (añadido en el ciclo del
  AC-6, 2026-12-04)

### Limpieza (lo anotado para la fase 8)

**AC-7 — Las líneas cortadas y las palabras partidas con guion de los PDF se unen**
- **Dado** el Reglamento 261/2004, con «los pasa-» al final de una línea y «jeros recibirán» en la siguiente
- **Cuando** se trocea
- **Entonces** el fragmento dice «los pasajeros recibirán», en una sola línea
- **Y** en los fragmentos del 261/2004 no queda ninguna palabra partida por un guion al final de línea

**AC-8 — El ruido de cabeceras y pies de los PDF no llega a los fragmentos**
- **Dado** las leyes y Sanidad
- **Cuando** se trocean
- **Entonces** ningún fragmento contiene como línea propia «Diario Oficial de la Unión Europea», «BOLETÍN OFICIAL DEL
  ESTADO», «LEGISLACIÓN CONSOLIDADA», «Página N», la línea «1997R2027 — ES — …» ni «LA SALUD TAMBIÉN VIAJA»
- **Y** las líneas de la cabecera del DOUE («ES», «L 46/2») se quitan solo en esa cabecera: un dato del texto que
  coincida con ellas en otro sitio se queda

**AC-9 — Los restos de página de los HTML no llegan a los fragmentos**
- **Dado** los HTML de Tu Europa, Exteriores, AESA y EASA
- **Cuando** se trocean
- **Entonces** ningún fragmento contiene «Compartir esta página» ni sus enlaces a redes, «Elegir país Abrir Cerrar»,
  el bloque «Más información» de noticias de Exteriores, «¿No encuentras lo que buscas?» / «Contacta» de AESA, las
  migas «## You are here» de EASA (Home › Domains › …; añadido al empezar `tdd`, 2026-12-04) ni el comentario
  `<!-- imagen: Se abre en ventana nueva … -->`
- **Y** el texto de los enlaces que llevaban ese icono se queda («Registro de viajeros»)
- **Y** ningún fragmento lleva caracteres invisibles de formato (los U+200B de Exteriores dentro de palabras:
  «Alemani​a» sale «Alemania»), y una palabra partida con guion blando al final de línea se sigue uniendo (añadido
  en el cierre tras `simplify`, 2026-12-04)

### Casos límite

**AC-10 — Lo que no tiene texto no da fragmento**
- **Dado** una página sin texto tras quitar el ruido, una sección con solo su título y la cabecera de un documento de
  `empresa/` con menos de 25 palabras
- **Cuando** se trocea
- **Entonces** ninguna de las tres da un fragmento
- **Y** la cabecera de cualquier otro Markdown con menos de 25 palabras tampoco, como en `leer_md` de clase (el
  banner de las páginas de Exteriores, solo `<!-- imagen (…RecomendacionesViaje.jpg) -->`; añadido en el cierre tras
  `simplify`, 2026-12-04)

**AC-11 — La lectura «sin revisar» de Sanidad viaja en la ficha**
- **Dado** Sanidad, con `reviewed: false` en su front matter, y las leyes con `reviewed: true`
- **Cuando** se trocea
- **Entonces** todos los fragmentos de Sanidad llevan `reviewed: false` y los de las leyes `reviewed: true`

**AC-12 — El mismo Markdown da siempre el mismo archivo**
- **Dado** el mismo `rag/markdown/`
- **Cuando** se lanza el comando dos veces
- **Entonces** los dos `chunks.jsonl` son idénticos byte a byte, con los mismos `id`

### Errores

**AC-13 — Sin Markdown no se trocea nada**
- **Dado** que `rag/markdown/` no existe o no tiene ningún `.md`
- **Cuando** se lanza el comando
- **Entonces** para con un mensaje que dice que falta la conversión (`python -m rag.conversion`)
- **Y** el `chunks.jsonl` anterior, si había, no cambia

**AC-14 — Un Markdown sin front matter válido para el troceo sin dejar un JSONL a medias**
- **Dado** un `.md` en `rag/markdown/` sin front matter o sin `source`
- **Cuando** se lanza el comando
- **Entonces** para con un mensaje que nombra ese archivo
- **Y** el `chunks.jsonl` anterior no cambia y no queda ningún `.tmp`

### No funcionales

**AC-15 — Los fragmentos no van a git**
- **Dado** `rag/chunks/chunks.jsonl`, que incluye AESA y Exteriores (uso privado; el repo es público)
- **Cuando** se comprueba con `git check-ignore rag/chunks/chunks.jsonl`
- **Entonces** git lo ignora

## Definición de hecho

- [x] Cada AC cubierto por un test en verde (AC-15, con el comando que dice)
- [x] Toda la suite del proyecto en verde (`uv run pytest`)
- [x] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde
- [x] Corpus real troceado: número de fragmentos por carpeta y una muestra revisada con Mario (una ley por página,
      Exteriores por secciones, la v1 sustituida)
- [x] `rag/AGENTS.md`, fila 8 del `AGENTS.md` raíz y fila de `docs/AGENTS.md` actualizados; decisión pendiente 1 de
      `PROYECTO.md` marcada como resuelta
- [x] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- El comando (`python -m rag.chunking`), la ruta (`rag/chunks/chunks.jsonl`) y los nombres de los campos son
  propuestas; se pueden cambiar en `tdd` antes del primer test.
- `status` solo tiene valor en `empresa/` («vigente» por su cabecera «Vigente desde», «sustituido» por la regla); en
  leyes, Sanidad y HTML va vacío, porque su ficha no dice estado. Las marcas de modificación del texto consolidado
  del 2027/97 (`▼B`, `▼M1`) se quedan: son parte del documento.
- La sección de un PDF es su página: clase saca el rótulo de la cabecera de DropLab, que nuestras leyes no tienen. Los
  `##` de Sanidad (que repiten el apartado en cada página) no cortan.
- El `id` es la posición en el corpus, como en clase, recorriendo `markdown/` en orden de ruta. Si un documento cambia,
  los ids de detrás cambian; conservarlos al ampliar (`09_indice_junio.py`) se decide en TRAVEL-018/019.
- Sin evento de telemetría: `PROYECTO.md` §8 no lo pide para el troceo y clase no lo tiene.

**Preguntas abiertas**
- Ninguna para empezar. El tamaño (320 palabras) es el de clase; se revisa con el Hit@k de TRAVEL-020.

**Límites conocidos (cierre, 2026-12-04; se miran con el Hit@k de TRAVEL-019/020):**
- Quedan unas 7 secciones que son listas de enlaces: el menú «Security» de AESA, «Downloads» y «Related Content»
  de EASA, y «Más información», «Preguntas frecuentes» y «Ver la principal información» de Tu Europa. Una regla
  general (80 % de líneas de enlaces) casi se lleva la lista de hospitales de «Portugal › Sanidad» y no cogía las
  de EASA: se dejan. Si alguna sale arriba en una pregunta, su título va a `REMNANT_SECTIONS`.
- Los enlaces de Exteriores llevan el título «Se abre en ventana nueva: URL» (60 fragmentos): se deja.
- La regla «sustituye a» solo ve la frase si su fragmento existe: en la v2 de cancelación está en la cabecera, que
  pasa de 25 palabras (unas 30). Si esa cabecera se acortara, la v1 dejaría de salir sustituida.

**Revisión de código (`/code-review`, 2026-12-04): 10 hallazgos arreglados, con un test cada uno (8 tests)**
- Una línea de PDF con solo caracteres invisibles ya no rompe `join_lines`, y los invisibles se quitan línea a línea
  antes de buscar el ruido (una cabecera con U+FEFF se reconoce). El guion blando al final de línea pasa a «-».
- La unión de guiones solo une letras con la siguiente en minúscula: un código cortado («POL-CAN-» / «2025-02»)
  conserva su guion. En el corpus real, las 149 uniones eran de este tipo: no cambia nada.
- Un Markdown sin cuerpo no da fragmento (antes, `IndexError`). Los subtítulos de una sección de resto también son
  resto. El «Abrir Cerrar» del acordeón de Tu Europa se quita de los títulos (7 citas).
- Un Markdown inválido para nombrando el archivo en todos los casos: YAML roto, no UTF-8, sin `folder`, `title`,
  `license`, `official` o `reviewed`, y un PDF sin marca de página o con texto antes de la primera.
- La regla «sustituye a» solo la aplican los documentos con código (`empresa/`), sin cambiar la regla de clase; un
  documento de `empresa/` sin «Documento …» no tiene clave ni la línea «( v, …)» en el texto indexado.
