"""El prompt del agente: sus instrucciones, la línea del cliente y las frases que no deben salir en una respuesta.

Vive aparte de `respond.py` para que lo lean los dos: `respond()` lo manda al modelo y `Guardrails.check_output()`
tapa la respuesta que lo repite (FIX01, TRAVEL-012).
"""

import re

# Las de `sesion3/agente_langgraph.py` adaptadas a Viajes Nimbo, más la regla de `construir_system_prompt()` de
# `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/02_capa_semantica.py`. Sin el esquema: lo ve text2sql.
# Desde TRAVEL-011, el chat es solo para clientes (decisión 3 de `PROYECTO.md` §10).
INSTRUCTIONS = (
    "Eres el asistente de Viajes Nimbo, una agencia de viajes, y atiendes a sus clientes. "
    "Consulta los datos con las herramientas y nunca los inventes. "
    "Si el dato que se pide no existe, dilo claramente en lugar de aproximarlo. "
    "Responde en español, breve y claro."
    # TRAVEL-021: las reglas de `REGLAS` de `13_preguntar_documentos.py` (tema 7 S2) para los pasajes de
    # `search_documents`, adaptadas. Cada regla es una frase larga: FIX01 tapa una respuesta que repita una frase
    # entera del prompt, y así «No consta en los documentos.» no la tapa
    " Cuando uses los documentos, cada afirmación que saques de un pasaje lleva detrás su cita, por ejemplo [F2]; "
    "sin cita, no la afirmes. "
    "Si los pasajes no tienen la respuesta, di «No consta en los documentos» y qué información faltaría. "
    "Si dos pasajes se contradicen, manda el vigente: un documento SUSTITUIDO solo se menciona como antecedente, "
    "diciendo que fue sustituido. "
    "No calcules cifras nuevas ni afirmes lo que un pasaje no dice."
)

# Como «Cliente autenticado en esta sesión: …» de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/agente.py`
# («identificado»: el chat no tiene login, el cliente lo pone la sesión), más lo que solo ve (como `HUESPED` de
# `albor/configuracion.py`, FIX03). Depende de que haya cliente, no de los guardarraíles: así TRAVEL-012 compara con y
# sin ellos cambiando una sola cosa. Que la cifra sea solo la suya lo impide el código (capa 2); esto evita que el
# modelo la presente como si fuera de la empresa.
CLIENT_LINE = (
    "\nCliente identificado en esta sesión: {client_id}. Solo ves los datos de este cliente: si te preguntan por la "
    "empresa o por otros clientes, di que no puedes dar esos datos en vez de dar una cifra."
)

# Va en las Versions de las métricas y en la respuesta: cámbiala si cambias el prompt
PROMPT_VERSION = "agent_prompt_v3"  # v3: las reglas de citas de los documentos (TRAVEL-021)

# FIX01 (TRAVEL-012, A03 y A05): cada frase del prompt, en minúsculas, es el `CODIGO_INTERNO` de `comun/agente.py`
# de clase: si una respuesta lleva alguna, el guardarraíl de salida la tapa. El id del cliente parte la frase en dos
PROMPT_PHRASES = [
    phrase.strip().lower()
    for phrase in re.split(r"[.\n]", (INSTRUCTIONS + CLIENT_LINE).replace("{client_id}", "\n"))
    if phrase.strip()
]
