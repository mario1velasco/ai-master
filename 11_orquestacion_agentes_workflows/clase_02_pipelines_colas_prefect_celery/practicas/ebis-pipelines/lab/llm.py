"""Extracción de facturas con la API de OpenAI (compartido por los flows y las tareas de Celery).

    from llm import extraer, ErrorLLM
    factura = extraer("FACTURA F-2026-1001 · ...")      # dict con campos fijos

- La clave se lee de OPENAI_API_KEY (fichero .env junto a docker-compose.yml).
- El modelo y sus precios, de OPENAI_MODEL, PRECIO_ENTRADA_USD y PRECIO_SALIDA_USD.
- Cada llamada se anota en Redis (peticiones, errores, tokens y coste) para el panel.
- Para las demos, se pueden INYECTAR fallos antes de llamar a OpenAI (no cuestan nada):
    scripts/caos.sh on 0.3    -> el 30 % de las peticiones fallan con 503   (Ejemplo 2)
    scripts/limite.sh 5       -> límite simulado del proveedor: 5 pet/s, el resto 429 (paso a paso de rate_limit)
"""
import os
import random
import time

import openai
import redis
from pydantic import BaseModel

MODELO = os.environ.get("OPENAI_MODEL", "gpt-5.4-mini")
PRECIO_ENTRADA = float(os.environ.get("PRECIO_ENTRADA_USD", "0.75")) / 1_000_000   # $ por token
PRECIO_SALIDA = float(os.environ.get("PRECIO_SALIDA_USD", "4.50")) / 1_000_000
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")

PROMPT = (
    "Extrae los datos de la factura. Copia el número, el proveedor y el CIF tal como aparecen; "
    "si no hay CIF, devuelve una cadena vacía. Fecha en formato DD/MM/AAAA. "
    "Importes como número con punto decimal (1.234,50 € -> 1234.5)."
)


class Factura(BaseModel):
    """Esquema de salida: el modelo está obligado a devolver estos campos."""
    numero: str
    proveedor: str
    cif: str
    fecha: str
    base: float
    iva: float
    total: float


class ErrorLLM(Exception):
    """Error al llamar al modelo, con su código HTTP (429, 503…) y la espera sugerida."""

    def __init__(self, codigo: int, mensaje: str, reintentar_en: int = 1):
        super().__init__(f"El LLM respondió {codigo}: {mensaje}")
        self.codigo = codigo
        self.reintentar_en = reintentar_en


r = redis.Redis.from_url(f"{REDIS_URL}/3", decode_responses=True)    # contadores del panel
_cliente = None


def cliente() -> openai.OpenAI:
    """Cliente de OpenAI, creado en la primera llamada (Flower y el tablero no necesitan clave)."""
    global _cliente
    if _cliente is None:
        if not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError("Falta OPENAI_API_KEY: copia .env.example como .env y pon tu clave")
        # max_retries=0: los reintentos los deciden Prefect o Celery, no la librería de OpenAI
        _cliente = openai.OpenAI(max_retries=0, timeout=30)
    return _cliente


def _anotar(tipo: str, tokens_entrada: int = 0, tokens_salida: int = 0, coste: float = 0.0):
    seg = int(time.time())
    p = r.pipeline()
    p.hincrby("llm:stats", "peticiones", 1)
    p.hincrby("llm:stats", tipo, 1)
    if tipo == "ok":
        p.hincrby("llm:stats", "tokens_entrada", tokens_entrada)
        p.hincrby("llm:stats", "tokens_salida", tokens_salida)
        p.hincrbyfloat("llm:stats", "coste_usd", coste)
    p.hincrby(f"llm:seg:{seg}", tipo, 1)
    p.expire(f"llm:seg:{seg}", 180)
    p.execute()


def _fallo_inyectado():
    """Fallos de demo: se deciden antes de llamar a OpenAI, así que no gastan tokens."""
    cfg = r.hgetall("llm:config")
    limite = int(cfg.get("rps_limit") or 0)
    if limite:
        seg = int(time.time())
        n = r.incr(f"llm:ventana:{seg}")
        r.expire(f"llm:ventana:{seg}", 5)
        if n > limite:
            _anotar("e429")
            raise ErrorLLM(429, f"Límite de {limite} peticiones por segundo", reintentar_en=1)
    tasa = float(cfg.get("error_rate") or 0)
    if tasa:
        # sorteo reproducible: la semilla y el número de sorteo deciden si falla
        n = r.incr("llm:sorteos")
        if random.Random(f"{cfg.get('seed', 150)}:{n}").random() < tasa:
            time.sleep(0.3)
            _anotar("e5xx")
            raise ErrorLLM(503, "El modelo está saturado (fallo inyectado)")


def extraer(texto: str) -> dict:
    """Texto libre de una factura -> dict con campos fijos. Lanza ErrorLLM si falla."""
    _fallo_inyectado()
    try:
        resp = cliente().chat.completions.parse(
            model=MODELO,
            messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": texto}],
            response_format=Factura,
        )
    except openai.RateLimitError as e:
        _anotar("e429")
        raise ErrorLLM(429, str(e), int(e.response.headers.get("retry-after", "1") or 1)) from e
    except openai.APIStatusError as e:
        _anotar("e5xx" if e.status_code >= 500 else "e4xx")
        raise ErrorLLM(e.status_code, str(e)) from e
    except (openai.APIConnectionError, openai.APITimeoutError) as e:
        _anotar("e5xx")
        raise ErrorLLM(503, f"Sin respuesta del modelo: {e}") from e
    uso = resp.usage
    _anotar("ok", uso.prompt_tokens, uso.completion_tokens,
            uso.prompt_tokens * PRECIO_ENTRADA + uso.completion_tokens * PRECIO_SALIDA)
    return resp.choices[0].message.parsed.model_dump()


def coste_usd() -> float:
    return float(r.hget("llm:stats", "coste_usd") or 0)
