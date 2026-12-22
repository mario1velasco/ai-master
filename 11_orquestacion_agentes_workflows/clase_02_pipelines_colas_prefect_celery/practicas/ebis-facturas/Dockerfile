FROM python:3.12-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy EBIS_DB=/data/ebis_facturas.db
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
VOLUME /data
EXPOSE 8000
CMD ["uv", "run", "--no-dev", "ebis-facturas-api"]
