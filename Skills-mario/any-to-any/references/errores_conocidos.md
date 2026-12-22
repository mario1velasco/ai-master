# Errores conocidos

Fallos que ya han ocurrido al usar esta skill, su causa y cómo se evitan. Añade una entrada cada vez que algo falle (formato en el `CLAUDE.md` de la raíz). Si el fallo nace en una skill hermana, documéntalo allí y enlázalo aquí.

## markitdown cambia valores de Excel (2026-10-09)
- **Síntoma:** en la extracción de un `.xlsx` aparecían `10.0` donde la celda tenía `10` y `NaN` en celdas vacías.
- **Causa:** markitdown convierte las hojas con pandas, que pasa las columnas numéricas a float y marca los vacíos como NaN.
- **Solución:** `scripts/convert_docs.py` usa un conversor propio para hojas (`sheet_xlsx`, `sheet_xls`, `sheet_csv`) en vez de markitdown.
- **Prevención:** las hojas de cálculo y CSV son tipo `sheet` en `inventory.py`; no las pases por markitdown.

## markitdown añade rótulos que no están en el original (2026-10-09)
- **Síntoma:** `### Notes:` en las notas del orador de PowerPoint, nombres de fichero de imagen como texto (`![pagina_2.png](Picture3.jpg)`) y filas de cabecera vacías en tablas de Word.
- **Causa:** son marcas de markitdown, no contenido del documento; en PDF/DOCX se verían como texto.
- **Solución:** `clean_markitdown` y `drop_empty_table_headers` en `scripts/convert_docs.py` los pasan a comentarios invisibles o los corrigen.
- **Prevención:** si aparece un rótulo nuevo de markitdown, añádelo a `clean_markitdown` y a `references/formatos_entrada.md`.

## El PDF perdía caracteres CJK en silencio (2026-10-09)
- **Síntoma:** `check_output.py` fallaba con `delete: .md «東京» ↔ x.pdf «»`.
- **Causa:** la fuente de reserva para Unicode (DejaVu Sans) no tiene glifos CJK. El fallo venía de `text-resume/scripts/md_to_pdf.py`, del que este script es copia: ver `../../text-resume/references/errores_conocidos.md`.
- **Solución:** `scripts/md_to_pdf.py` busca una fuente TrueType de reserva con `fc-list` por carácter y falla si no hay ninguna (arreglado también en text-resume).
- **Prevención:** no ignores un FALLO de `check_output.py`; si `md_to_pdf.py` dice que faltan fuentes, instala una que tenga esos caracteres.

## La transcripción de audio fallaba con «metadata_errors» (2026-10-09)
- **Síntoma:** `process_audio.py` → `error: falló la transcripción` con `TypeError: open() got an unexpected keyword argument 'metadata_errors'`.
- **Causa:** `av 19` incompatible con `faster-whisper 1.2.1` (skill hermana audio-decoder): ver `../../audio-decoder/references/errores_conocidos.md`.
- **Solución:** `av==18.1.0` fijado en los requirements; `setup_env.py` ahora reinstala si las versiones no coinciden con las fijadas.
- **Prevención:** ejecuta `python3 ../scripts/setup_env.py` tras actualizar el repo.

## `$PY` apuntaba a un .venv que no existe (2026-11-11)
- **Síntoma:** `ls: cannot access '/home/mario/ebis/.venv/bin/python': No such file or directory` al definir `PY` como decía `SKILL.md`.
- **Causa:** `PY="$(git rev-parse --show-toplevel)/.venv/bin/python"` da la raíz del repo git que contiene a Skills-mario (p. ej. `ebis/`), no la carpeta Skills-mario, cuando Skills-mario no es un repo propio. El `.venv` está en la raíz de Skills-mario (`scripts/_env.py` ya lo buscaba así, por ruta relativa).
- **Solución:** `PY="$(cd .. && pwd)/.venv/bin/python"` (ruta absoluta, sin `../`) en el `CLAUDE.md` de la raíz y en los `SKILL.md` de any-to-any, img-to-text, text-resume, audio-decoder, presentacion-open y campus-video-download.
- **Prevención:** no uses `git rev-parse` para localizar el `.venv`; define `PY` siempre desde la carpeta de la skill.

## check_markdown daba FALLO en PDF con ligaduras y tablas estrechas (2026-11-25)
- **Síntoma:** al pasar a Markdown la guía del día 2 del tema 10 (PDF de Google Docs), `check_markdown.py` daba `FALLO: palabra(s) añadidas: flujo, especificación, Comprobaciones, devolucion_fuera_de_plazo…` aunque el `final.md` decía exactamente lo mismo que el PDF. La extracción también avisaba `OMITIDO?/AÑADIDO?` con `completarflujo`.
- **Causa:** tres fallos del comparador: (1) el PDF guarda «fi»/«fl» como un solo glifo de ligadura (`ﬁ`, `ﬂ`) y `bruto.md` los copiaba tal cual, así que `flujo` ≠ `ﬂujo`; (2) `inline_text` convertía cada salto de línea en espacio antes de `join_hyphens`, de modo que los cortes con guion dentro de un párrafo («completar-\nflujo») nunca se unían, aunque el docstring lo prometía; (3) en celdas estrechas el PDF parte palabras sin guion («Comprobaci» / «ones») y, al mezclar columnas, deja los trozos separados por texto de otras celdas.
- **Solución:** `scripts/_md.py`: `LIGATURES` y `nfc()` deshacen las ligaduras al comparar, e `inline_text(…, soft="\n")` conserva los saltos para comparar (para mostrar sigue usando espacio). `scripts/convert_docs.py`: `bruto.md` sale ya sin ligaduras. `scripts/check_markdown.py`: `join_cell_splits` une en la referencia 2 o 3 trozos (seguidos, o no seguidos si todos sobran y juntos forman exactamente la palabra de `final.md`) y lo avisa como **UNIDO**; los bloques `<!-- original -->` y `<!-- transcripcion -->` de una sola línea se quitan sin partir la fila de la tabla.
- **Prevención:** revisa en la vista de página cada palabra del AVISO UNIDO. Si markitdown desordena una celda y el segundo lector la tiene en orden, recupérala con un bloque `<!-- original: segundo_lector.txt -->` dentro de la celda (`references/reglas_formato.md`).

## Diapositiva con una sola palabra marcada «SIN TEXTO» (2026-11-25)
- **Síntoma:** `inventory.py` marcó como `SIN TEXTO` la página 57 de unas diapositivas («Descanso», 11 caracteres) y `finalize.py` exigía un bloque `<!-- transcripcion -->`.
- **Causa:** `MIN_PAGE_CHARS = 25`: una página con menos caracteres se trata como escaneada. Las portadillas de sección de una presentación pueden quedar por debajo.
- **Solución:** no se cambió el umbral (protege de páginas escaneadas con solo el número de página); se transcribió la página con img-to-text y se insertó con su bloque, como manda el flujo. Cuesta un minuto.
- **Prevención:** si la vista de página muestra que el texto ya está en `bruto.md`, transcríbela igualmente (es corta) y quita del texto de alrededor la copia de `bruto.md`, que saldrá como QUITADO.

## «<palabra>» de un PDF desaparecía de bruto.md y daba FALLO por palabra añadida (2026-12-22)
- **Síntoma:** al pasar a Markdown las diapositivas del tema 11 sesión 2, `check_markdown.py` daba `FALLO: 1 palabra(s) añadidas: cola` en un bloque de código que copiaba literalmente `"<ruta.del.módulo>.<función>": {"queue": "<cola>"}`.
- **Causa:** markitdown deja el texto del PDF sin escapar; en `bruto.md`, `<cola>` tiene forma de etiqueta HTML y markdown-it lo convierte en `html_inline`, que `inline_text` (en `scripts/_md.py`) cambiaba por un espacio. La palabra se perdía en la referencia, y la copia fiel en `final.md` (dentro de un bloque de código) parecía añadida. `<función>` no fallaba porque con tilde no es un nombre de etiqueta válido.
- **Solución:** `scripts/_md.py`: `inline_text` solo descarta las etiquetas HTML reales (`HTML_TAGS`: `br`, `b`, `span`…) y los comentarios; cualquier otra `<palabra>` cuenta como texto (`FAKE_TAG`).
- **Prevención:** si un FALLO de palabra añadida señala algo entre `<` y `>`, mira si en `bruto.md` estaba sin escapar; no lo quites de `final.md` si está en el original.
