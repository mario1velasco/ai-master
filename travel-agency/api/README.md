# api

La API del chat de Viajes Nimbo (FastAPI, con las capas de `llm-customer-support-triage/`): un cliente pregunta por
HTTP y le contesta el agente (`agent/`). Sesiones, límite de tokens por cliente y día, escalado a una persona, traza
de cada turno y alertas.

```bash
make install && make dev     # http://127.0.0.1:8200  ·  documentación interactiva en /docs
make test                    # sin Ollama
```

- Tutorial con `make` y `curl`: [docs/probar-con-make.md](docs/probar-con-make.md)
- Tutorial con Postman: [docs/probar-con-postman.md](docs/probar-con-postman.md)
- Para agentes y detalle: [AGENTS.md](AGENTS.md) · diseño: [../PROYECTO.md](../PROYECTO.md) §7 y §8 · ticket:
  [TRAVEL-014](../docs/tickets/TRAVEL-014-api-chat.md)
