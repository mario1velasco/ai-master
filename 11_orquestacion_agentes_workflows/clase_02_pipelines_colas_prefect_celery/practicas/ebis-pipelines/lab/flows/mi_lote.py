"""Ejercicio 2 · Tu pipeline de facturas con Prefect (punto de partida).

Las tasks ya están escritas. Completa el flow siguiendo el enunciado (Partes 2, 3 y 4).
Si te atascas, la solución está en lab/solucion/mi_lote.py.

leer lote ─▶ extraer con LLM (una task por factura) ─▶ validar (API) ─▶ registrar (API) ─▶ informe

    python flows/mi_lote.py                          # 10 facturas, sin reintentos
    python flows/mi_lote.py --reintentos 4           # Parte 3: API del modelo inestable
    python flows/mi_lote.py --cache                  # Parte 4: relanzar sin volver a pagar
    python flows/mi_lote.py --cache --cambiar 1      # Parte 4: solo se extrae la factura cambiada
"""
import argparse
import sys
from datetime import timedelta

import httpx
from prefect import flow, task
from prefect.artifacts import create_markdown_artifact, create_table_artifact
from prefect.cache_policies import INPUTS, TASK_SOURCE
from prefect.task_runners import ThreadPoolTaskRunner
from prefect.tasks import exponential_backoff

sys.path.insert(0, "/lab")
from comun import API_URL, CABECERAS_API, generar_lote  # noqa: E402
import llm  # noqa: E402


# ── Tasks: ya están escritas ──────────────────────────────────────────────────

@task
def leer_lote(n: int, cambiar: int) -> list[str]:
    """Devuelve n facturas en texto libre (siempre las mismas)."""
    return generar_lote(n, cambiar)


def _nombre_extraer() -> str:
    from prefect.runtime import task_run
    return "extraer-" + task_run.parameters["texto"].split()[1]   # extraer-F-2026-1001


@task(task_run_name=_nombre_extraer)
def extraer_factura(texto: str) -> dict:
    """Una llamada al LLM por factura: texto libre -> JSON con campos fijos."""
    return llm.extraer(texto)      # si el modelo falla, lanza ErrorLLM: la task queda en Failed


@task(task_run_name="validar-{factura[numero]}")
def validar(factura: dict) -> dict:
    """Las reglas de negocio viven en la API: el pipeline solo las invoca."""
    r = httpx.post(f"{API_URL}/facturas/validar", json=factura, headers=CABECERAS_API, timeout=10)
    r.raise_for_status()
    v = r.json()
    return {**factura, "estado": v["estado_sugerido"], "errores": v["errores"]}


@task(task_run_name="registrar-{factura[numero]}")
def registrar(factura: dict) -> str:
    """POST idempotente: 201 la primera vez, 200 si el número ya existía."""
    datos = {k: v for k, v in factura.items() if k != "errores"}
    r = httpx.post(f"{API_URL}/facturas", json=datos, headers=CABECERAS_API, timeout=10)
    r.raise_for_status()
    return "nueva" if r.status_code == 201 else "ya existía"


@task
def informe(facturas: list[dict], altas: list[str], coste: float) -> dict:
    """Publica dos artifacts en la interfaz de Prefect: la tabla del lote y un resumen."""
    por_estado = {e: sum(f["estado"] == e for f in facturas) for e in ("OK", "revisar", "rechazar")}
    create_table_artifact(
        key="mi-lote",
        table=[{"número": f["numero"], "proveedor": f["proveedor"], "total €": f["total"],
                "estado": f["estado"], "motivo": "; ".join(f["errores"])} for f in facturas],
        description="Facturas del lote y estado asignado por la API",
    )
    create_markdown_artifact(
        key="mi-lote-resumen",
        markdown=(
            f"## Mi lote · {len(facturas)} facturas\n\n"
            f"| OK | Revisar | Rechazar | Nuevas | Ya existían | Coste LLM |\n|---|---|---|---|---|---|\n"
            f"| {por_estado['OK']} | {por_estado['revisar']} | {por_estado['rechazar']} | "
            f"{altas.count('nueva')} | {altas.count('ya existía')} | {coste:.4f} $ |\n"
        ),
    )
    return por_estado


# ── Flow ──────────────────────────────────────────────────────────────────────

@flow(name="mi-lote", log_prints=True, task_runner=ThreadPoolTaskRunner(max_workers=8))
def mi_lote(n: int = 10, reintentos: int = 0, cache: bool = False, cambiar: int = 0):
    coste_inicial = llm.coste_usd()
    extraer = extraer_factura

    # Parte 3 · Reintentos: copia de la task con otras opciones, sin tocar su código
    extraer = extraer.with_options(
        retries=reintentos,
        retry_delay_seconds=exponential_backoff(backoff_factor=1),   # 1, 2, 4, 8 s
    )

    # Parte 4 · Caché: clave = argumentos + código de la task
    if cache:
        extraer = extraer.with_options(
            cache_policy=INPUTS + TASK_SOURCE,
            cache_expiration=timedelta(days=1),
        )

    # Parte 2 · El pipeline
    textos = leer_lote(n, cambiar)
    facturas = extraer.map(textos)          # fan-out: una task run por factura
    validadas = validar.map(facturas)
    altas = registrar.map(validadas)
    resumen = informe(validadas.result(), altas.result(), llm.coste_usd() - coste_inicial)

    print(f"Lote terminado: {resumen} · coste LLM {llm.coste_usd() - coste_inicial:.4f} $")
    return resumen


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=10)
    p.add_argument("--reintentos", type=int, default=0)
    p.add_argument("--cache", action="store_true")
    p.add_argument("--cambiar", type=int, default=0)
    a = p.parse_args()
    mi_lote(n=a.n, reintentos=a.reintentos, cache=a.cache, cambiar=a.cambiar)
