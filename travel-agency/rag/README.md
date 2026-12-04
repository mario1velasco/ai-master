# rag

Corpus documental (`corpus/`), conversión a Markdown (`conversion/` → `markdown/`), troceo en fragmentos
(`chunks/`) y búsqueda híbrida BM25 + FAISS + RRF + reranker (sección 4).

## De los originales a la búsqueda

El RAG no lee ninguna carpeta en directo: busca en un índice, y el índice se crea a partir de
`chunks/chunks.jsonl`. Cada paso lee solo lo que deja el anterior:

```
corpus/              originales (PDF, HTML, Markdown de empresa, Parquet de tabiji)
   │  python -m rag.conversion          (fase 4, TRAVEL-015 y TRAVEL-016)
   ▼
markdown/            43 documentos en Markdown con su ficha (front matter)
   │  python -m rag.chunking            (fase 8, TRAVEL-017)
   ▼
chunks/chunks.jsonl  fragmentos con su ficha y su cita   ◄── tabiji entra aquí (TRAVEL-018),
   │                                                          leído directamente de corpus/general/tabiji/
   │  crear el índice                   (TRAVEL-019)
   ▼
índice (vectores bge-m3 + BM25)  ──►  rag.search(pregunta)  ──►  tool search_documents del agente (TRAVEL-021)
```

- `markdown/` solo lo lee el troceo.
- `chunks/chunks.jsonl` es la entrada del índice, como `rag/corpus.jsonl` de clase (tema 7 S2), que es lo que lee
  `11_indice.py`. Va fuera de git: incluye AESA y Exteriores, de uso privado.
- Dónde se guarda el índice, y si va a git, se decide en TRAVEL-019.

Ver [`AGENTS.md`](AGENTS.md) y [`../PROYECTO.md`](../PROYECTO.md).
