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
   │  python -m rag.indexing            (fase 8, TRAVEL-019)
   ▼
index/               vectores bge-m3 (FAISS) + copia de la ficha + info.json
   │  rag.search(pregunta)              (TRAVEL-019; el BM25 se calcula al cargar el índice)
   ▼
pasajes con su cita  ──►  tool search_documents del agente (TRAVEL-021)
```

- `markdown/` solo lo lee el troceo.
- `chunks/chunks.jsonl` es la entrada del índice, como `rag/corpus.jsonl` de clase (tema 7 S2), que es lo que lee
  `11_indice.py`. Va fuera de git: incluye AESA y Exteriores, de uso privado.
- El índice va a `index/`, también fuera de git por lo mismo. Cómo funciona la búsqueda, paso a paso y con todas las
  combinaciones (modos, rerankers, público), en [`src/rag/README.md`](src/rag/README.md).

## Cómo ejecutarlo

Todos los comandos se lanzan desde `travel-agency/`, no desde `rag/`:

```bash
cd travel-agency                    # desde la raíz del repo (ebis/); si estás en rag/: cd ..
uv sync                             # la primera vez: instala el workspace
uv run python -m rag.conversion     # corpus/ → markdown/ (unos 6 s)
uv run python -m rag.chunking       # markdown/ y tabiji → chunks/chunks.jsonl (menos de 1 s)
uv run python -m rag.chunking --only tabiji --out /tmp/tabiji.jsonl   # solo una parte, para revisarla
uv run python -m rag.indexing       # chunks/chunks.jsonl → index/ (13 min en CPU; la 1.ª vez baja bge-m3, ~2,2 GB)
uv run python -m rag.retrieval "¿Qué compensación tengo si el vuelo llega 4 horas tarde?"   # probar una búsqueda
uv run pytest rag/tests             # tests de la conversión, el troceo, el índice y la búsqueda (con modelos falsos)
```

En una máquina nueva faltan los archivos que no están en git: AESA y Exteriores (uso privado) y el PDF de Sanidad
(más de 10 MB). Se descargan desde la URL de su fila en `corpus/SOURCES.md`, se comprueban las huellas (comandos en
[`AGENTS.md`](AGENTS.md), «Comprobar el corpus») y después se lanzan la conversión, el troceo y el índice.

## Formato de `chunks/chunks.jsonl`

Un fragmento por línea, en JSON (aquí, con sangría y el texto recortado para leerlo). Un PDF, por página:

```json
{
  "id": 545,
  "source": "leyes/reglamento_ce_261_2004.pdf",
  "folder": "leyes",
  "title": "Reglamento (CE) n.º 261/2004, derechos de los pasajeros aéreos (DOUE L 46/1, 17.2.2004)",
  "url": "https://eur-lex.europa.eu/legal-content/ES/TXT/PDF/?uri=CELEX:32004R0261",
  "license": "Reutilización libre UE (Decisión 2011/833/UE)",
  "official": true,
  "reviewed": true,
  "trusted": true,
  "audience": "cliente",
  "code": null, "version": null, "valid_from": null, "owner": null, "key": null, "status": null,
  "section": "",
  "page": 5,
  "citation": "reglamento_ce_261_2004.pdf · pág. 5",
  "text": "Artículo 7\nDerecho a compensación\n1.\nCuando se haga referencia al presente artículo, …",
  "indexed_text": "Reglamento (CE) n.º 261/2004, … · pág. 5\nArtículo 7\nDerecho a compensación\n…"
}
```

Un documento de `empresa/`, por secciones, con su versión y, si otro lo sustituye, de dónde sale:

```json
{
  "id": 136,
  "source": "empresa/politicas/historico/cancelacion_reembolsos_v1.md",
  "folder": "empresa",
  "title": "Viajes Nimbo · Política de cancelación y reembolsos (versión anterior)",
  "url": null,
  "license": "Apache 2.0 (nuestros)",
  "official": false,
  "reviewed": true,
  "trusted": true,
  "audience": "cliente",
  "code": "POL-CAN-2023-01",
  "version": "1",
  "valid_from": "01/09/2023",
  "owner": "Atención al cliente",
  "key": "POL-CAN-2023-01 v1",
  "status": "sustituido",
  "document_status": "vigente",
  "superseded_by": "POL-CAN-2025-02",
  "superseded_evidence": "cancelacion_reembolsos.md · Cabecera",
  "superseded_mention": "sustituye a POL-CAN-2023-01",
  "section": "Estado",
  "page": null,
  "citation": "cancelacion_reembolsos_v1.md · Estado",
  "text": "Esta versión estuvo en vigor del 01/09/2023 al 28/02/2025. …",
  "indexed_text": "Viajes Nimbo · Política de cancelación y reembolsos (versión anterior) (POL-CAN-2023-01 v1, sustituido, 01/09/2023) · Estado\nEsta versión estuvo en vigor…"
}
```

Un fragmento de tabiji (TRAVEL-018), leído de su Parquet: una estafa de una de nuestras 19 ciudades (o una sección de
la seguridad de un país), con la cabecera en español y el cuerpo en inglés, sin traducir:

```json
{
  "id": 848,
  "source": "general/tabiji/tabiji_scams.parquet",
  "folder": "general",
  "title": "tabiji · Estafas en París (Francia)",
  "url": "https://tabiji.ai/scams/paris/",
  "license": "CC BY 4.0",
  "official": false,
  "reviewed": true,
  "trusted": false,
  "audience": "cliente",
  "country": "Francia",
  "city": "París",
  "code": null, "version": null, "valid_from": null, "owner": null, "key": null, "status": null,
  "section": "París › The Gold Ring Trick",
  "page": null,
  "citation": "tabiji_scams.parquet · París › The Gold Ring Trick",
  "text": "The Gold Ring Trick\nYou're strolling along the Seine near Pont de l'Alma, …\nDónde: Along the Seine, Pont de l'Alma, near Champ de Mars\nCómo evitarla: Say 'Non, merci' and keep walking …\nGravedad: moderate · Frecuencia: common",
  "indexed_text": "tabiji · Estafas en París (Francia) · París › The Gold Ring Trick\nThe Gold Ring Trick\n…"
}
```

| Campo | Qué es |
|---|---|
| `id` | Posición en el corpus (0, 1, 2…), como en clase. Cambia si cambia un documento de delante |
| `source`, `folder`, `title`, `url`, `license`, `official` | La ficha del documento, de su front matter (de `corpus/SOURCES.md`) |
| `reviewed` | `false` si el texto viene de PaddleOCR y nadie lo ha revisado (la guía de Sanidad) |
| `trusted` | `false` si la fuente no es fiable (`PROYECTO.md` §9): tabiji y `empresa/pruebas/`. La guarda de resultados (TRAVEL-021) lo trata como datos, no como instrucciones |
| `audience` | Quién puede verlo (TRAVEL-019): en `empresa/`, lo que dice «Público:» de su cabecera (`cliente` o `interno`; `null` si no lo dice); fuera de `empresa/`, `cliente`. `rag.search(…, audience="cliente")` busca solo en esos |
| `country`, `city` | Solo en tabiji: el país y la ciudad en español («Francia», «París»; `city` en `null` en las secciones de seguridad por país) |
| `page` | La página del PDF; `null` en HTML y `empresa/` |
| `section` | La ruta de títulos («Francia › Seguridad»), «Cabecera» si va antes del primer título, o vacía en un PDF; «(2)», «(3)»… si la página o sección pasaba de 320 palabras y se partió |
| `citation` | Lo que se enseña al citar: archivo · página o sección |
| `code`, `version`, `valid_from`, `owner`, `key`, `status` | Solo en `empresa/`, de su cabecera; `key` lleva la versión («POL-CAN-2023-01 v1»). Fuera de `empresa/`, `null` |
| `superseded_by`, `superseded_evidence`, `superseded_mention`, `document_status` | Solo si otro documento dice «sustituye a» este: quién, dónde lo dice, la frase, y el estado que decía el propio documento |
| `text` | El texto del fragmento, limpio |
| `indexed_text` | Lo que se indexa (TRAVEL-019): una línea de contexto (título, versión y estado, página o sección) y debajo `text` |

Ver [`AGENTS.md`](AGENTS.md) y [`../PROYECTO.md`](../PROYECTO.md).
