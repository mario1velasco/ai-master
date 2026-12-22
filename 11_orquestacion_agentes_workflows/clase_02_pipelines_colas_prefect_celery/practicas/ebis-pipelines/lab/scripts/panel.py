"""Panel de terminal en vivo del LLM: peticiones, errores, tokens y coste.

Lee los contadores que lab/llm.py deja en Redis en cada llamada.

    python scripts/panel.py        (Ctrl+C para salir)
"""
import os
import time
from datetime import datetime

import redis
from rich.console import Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")
r = redis.Redis.from_url(f"{REDIS_URL}/3", decode_responses=True)
ANCHO = 50


def usd(x: float) -> str:
    return f"{x:,.4f} $".replace(",", "X").replace(".", ",").replace("X", ".")


def leer() -> dict:
    """Contadores y serie de los últimos 30 segundos, con el mismo formato que antes."""
    st = r.hgetall("llm:stats")
    cfg = r.hgetall("llm:config")
    ahora = int(time.time())
    serie = []
    for seg in range(ahora - 29, ahora + 1):
        d = r.hgetall(f"llm:seg:{seg}")
        serie.append({"segundo": seg, "ok": int(d.get("ok", 0)), "e429": int(d.get("e429", 0)),
                      "e5xx": int(d.get("e5xx", 0))})
    return {"peticiones": int(st.get("peticiones", 0)), "ok": int(st.get("ok", 0)),
            "e429": int(st.get("e429", 0)), "e5xx": int(st.get("e5xx", 0)),
            "tokens_entrada": int(st.get("tokens_entrada", 0)), "tokens_salida": int(st.get("tokens_salida", 0)),
            "coste_usd": float(st.get("coste_usd", 0)), "modelo": os.environ.get("OPENAI_MODEL", "gpt-5.4-mini"),
            "serie": serie,
            "config": {"error_rate": float(cfg.get("error_rate") or 0), "rps_limit": int(cfg.get("rps_limit") or 0)}}


def vista(s: dict) -> Group:
    cfg = s["config"]
    t = Table.grid(padding=(0, 3))
    for _ in range(7):
        t.add_column(justify="center")
    t.add_row(*[Text(x, style="bold #6B7B85") for x in
                ("Peticiones", "OK", "429", "5xx", "Tokens entrada", "Tokens salida", "Coste")])
    t.add_row(Text(str(s["peticiones"]), style="bold"), Text(str(s["ok"]), style="bold green"),
              Text(str(s["e429"]), style="bold yellow"), Text(str(s["e5xx"]), style="bold red"),
              Text(f"{s['tokens_entrada']:,}".replace(",", "."), style="bold"),
              Text(f"{s['tokens_salida']:,}".replace(",", "."), style="bold"),
              Text(usd(s["coste_usd"]), style="bold cyan"))
    serie = s["serie"][-15:]
    maximo = max([d["ok"] + d["e429"] + d["e5xx"] for d in serie] + [cfg["rps_limit"] or 0, 5])
    barras = Text()
    for d in serie:
        hora = datetime.fromtimestamp(d["segundo"]).strftime("%H:%M:%S")
        k = (ANCHO - 2) / maximo
        barras.append(f"{hora} ", style="#6B7B85")
        largos = [round(d[c] * k) for c in ("ok", "e429", "e5xx")]
        for largo, color in zip(largos, ("green", "yellow", "red")):
            barras.append("█" * largo, style=color)
        barras.append(" " * max(0, ANCHO + 1 - sum(largos)))
        barras.append(f" {d['ok']:>3} ok  {d['e429']:>3} 429  {d['e5xx']:>3} 5xx\n", style="#6B7B85")
    estado = (f"fallos inyectados: {int(cfg['error_rate'] * 100)} %   ·   "
              f"límite simulado: {cfg['rps_limit'] or 'sin límite'} pet/s")
    return Group(Panel(t, title=f"LLM · {s['modelo']} · peticiones y coste", border_style="#3298B3"),
                 Panel(barras, title="Peticiones por segundo (verde OK · amarillo 429 · rojo 5xx)",
                       subtitle=estado, border_style="#01415B"))


if __name__ == "__main__":
    with Live(refresh_per_second=4, screen=False) as live:
        while True:
            try:
                live.update(vista(leer()))
            except redis.RedisError:
                live.update(Text("Esperando a Redis…", style="yellow"))
            time.sleep(0.5)
