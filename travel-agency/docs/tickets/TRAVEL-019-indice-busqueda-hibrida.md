# TRAVEL-019 · Índice híbrido y `rag.search()` con reranker

> **Nombres en el código, en inglés.** Solo los comentarios, la documentación y el texto que lee el modelo van en
> castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`, `contracts/`) |
| Estado | **Borrador: solo la idea principal** (2026-12-04). Se planifica con `plan-ticket` al llegar |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, búsqueda, faiss, bm25, reranker, contratos |

## Idea principal

Con los fragmentos de TRAVEL-017 y TRAVEL-018, montar la búsqueda de `PROYECTO.md` §4 («Arquitectura del RAG»):

```
pregunta ─┬─► bge-m3 → FAISS IndexFlatIP (vectores normalizados)   rama densa
          └─► BM25 con tokenizador para códigos legales («261/2004») rama léxica
                    └──► RRF (k = 60) ─► reranker bge-reranker-v2-m3 ─► top-k
```

- `rag.search(question)` devuelve un `RagResult` con sus `RagHit` (pasaje, documento, página o sección, cita,
  score, ficha) y `metrics: RagMetrics` (ya existe en `contracts/`); span `rag.search` en la telemetría.
- Contratos `RagHit` / `RagResult` (pendientes desde la fase 1c).
- Presupuestos de partida: top-50 por rama → RRF → top-20 al reranker → top-5 (a ajustar con TRAVEL-020).
- Regla de versiones de `12_buscar.py`: si sale un fragmento sustituido, se avisa y se añade el vigente.
- Comando para crear el índice y probar una búsqueda.

## Para decidir al llegar

- Embeddings con bge-m3 en Ollama (`/api/embed`, como `11_indice.py`; ya está instalado) o con sentence-transformers.
- Índice FAISS (`PROYECTO.md`) frente a DuckDB con `list_cosine_similarity` (clase, tema 7); filtros por metadatos
  con `IDSelector`.
- BM25 propio de `12_buscar.py` o `rank_bm25` (tema 5), y cómo se adapta el tokenizador a «261/2004».
- Dónde corre el reranker (CPU, GTX 1650 de 4 GB junto al Qwen) y cuánto tarda.
- Si el índice va a git (incluye AESA y Exteriores: probablemente no).

**Referencias:** fila 8 de `travel-agency/AGENTS.md`; tema 7 S2 `11_indice.py`, `12_buscar.py`; tema 7 S3
`09_indice_junio.py`; tema 5 `clases/02`, `03` (RRF, `CrossEncoder`), `04` (FAISS), `05` (filtros), `07-RAG/src/umbra/`;
`docs/guia-indices-vectoriales.md`; `contracts/AGENTS.md` (contratos pendientes).
