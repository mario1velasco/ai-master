# TRAVEL-018 · Sacar fragmentos de tabiji para nuestros 8 países

> **Nombres en el código, en inglés.** Solo los comentarios, la documentación y el texto que lee el modelo van en
> castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`) |
| Estado | **Borrador: solo la idea principal** (2026-12-04). Se planifica con `plan-ticket` al llegar |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, tabiji, corpus |

## Idea principal

tabiji (`rag/corpus/general/tabiji/`, 5 Parquet con JSON anidado, CC BY 4.0) no pasa por la fase 4. Un lector propio,
como los de `S2/10_corpus.py` (tema 7), saca fragmentos de las filas de nuestros **8 países** (7 destinos + España)
y los añade al corpus de fragmentos de TRAVEL-017:

- **Texto limpio, un fragmento por idea** (una estafa, una sección de un país), sin `id`, URL ni `raw_json`.
- **Cabecera en español** (p. ej. «Estafas en París (Francia) · …») sobre el cuerpo en inglés, sin traducir.
- Ficha con `pais`, `ciudad`, `official: false` y la cita a tabiji.ai (licencia CC BY 4.0).
- Fuente **no fiable**: lo marca la ficha y lo usa la guarda de resultados de TRAVEL-021.
- Una sola versión; solo se prueba otra si su Hit@k sale mal (TRAVEL-020).

## Para decidir al llegar

- Si va en el mismo `chunks.jsonl` o en uno aparte, y cómo se conservan los ids (`S3/09_indice_junio.py`).
- Qué columnas de cada Parquet entran y cómo se parte un país largo.

**Referencias:** fila 8 de `travel-agency/AGENTS.md`; `S2/10_corpus.py` (lectores y ficha); TRAVEL-003 (`SOURCES.md`,
licencia); TRAVEL-017 (formato de los fragmentos).
