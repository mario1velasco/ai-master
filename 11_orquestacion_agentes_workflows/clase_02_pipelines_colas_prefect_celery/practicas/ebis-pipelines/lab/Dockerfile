# Imagen única para todo el código de la sesión: Prefect 3.9.6 + Celery 5.7 + Flower 2.2 + OpenAI
FROM prefecthq/prefect:3.9.6-python3.12
RUN pip install --no-cache-dir "celery[redis]==5.7.0" "flower==2.2.0" "openai==3.68.0" httpx rich
WORKDIR /lab
CMD ["sleep", "infinity"]
