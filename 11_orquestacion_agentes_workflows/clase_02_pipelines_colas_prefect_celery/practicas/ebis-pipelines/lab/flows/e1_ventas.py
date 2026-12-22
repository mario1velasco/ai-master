"""Ejemplo 1 · El DAG que se dibuja solo.

Informe diario de ventas de una tienda online con 7 tareas (las duraciones son las
de la diapositiva de ruta crítica, en segundos):

    A pedidos (3) ─▶ D limpiar (2) ─┐
    B cambios (3) ──────────────────┼─▶ E unir (2) ─┬─▶ F informe (1)
    C catálogo (3) ─────────────────┘               └─▶ G cargar (2)

    python flows/e1_ventas.py --serie      # ≈ 16 s: una tarea detrás de otra
    python flows/e1_ventas.py --paralelo   # ≈ 9 s: la ruta crítica A → D → E → G
"""
import sys
import time

from prefect import flow, task


@task
def extraer(fuente: str, segundos: int) -> dict:
    time.sleep(segundos)
    return {"fuente": fuente, "filas": {"pedidos": 5000, "cambios": 30, "catalogo": 1200}[fuente]}


@task
def limpiar(pedidos: dict) -> dict:
    time.sleep(2)
    return {**pedidos, "filas": pedidos["filas"] - 137}


@task
def unir(pedidos: dict, cambios: dict, catalogo: dict) -> dict:
    time.sleep(2)
    return {"ventas": pedidos["filas"], "monedas": cambios["filas"], "productos": catalogo["filas"]}


@task
def informe(datos: dict) -> str:
    time.sleep(1)
    return f"Informe: {datos['ventas']} pedidos válidos"


@task
def cargar(datos: dict) -> int:
    time.sleep(2)
    return datos["ventas"]


@flow(name="informe-ventas", log_prints=True)
def informe_ventas(paralelo: bool = False):
    inicio = time.perf_counter()
    if not paralelo:
        # Cada llamada espera a que termine la anterior
        a = extraer(fuente="pedidos", segundos=3)
        b = extraer(fuente="cambios", segundos=3)
        c = extraer(fuente="catalogo", segundos=3)
        d = limpiar(a)
        e = unir(d, b, c)
        f = informe(e)
        g = cargar(e)
    else:
        # .submit() lanza la tarea y devuelve un future al instante;
        # pasar un future a otra tarea = dibujar una arista del DAG
        a = extraer.submit(fuente="pedidos", segundos=3)
        b = extraer.submit(fuente="cambios", segundos=3)
        c = extraer.submit(fuente="catalogo", segundos=3)
        d = limpiar.submit(a)
        e = unir.submit(d, b, c)
        f = informe.submit(e)
        g = cargar.submit(e)
        f, g = f.result(), g.result()
    print(f"{f} · cargadas {g} filas · {time.perf_counter() - inicio:.1f} s")


if __name__ == "__main__":
    informe_ventas(paralelo="--paralelo" in sys.argv)
