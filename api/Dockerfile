# API de anayadev-web — FastAPI + Uvicorn sobre Python 3.12.
# Las dependencias se instalan desde uv.lock (uv sync --frozen); las apps y
# datos persistentes viven fuera de la imagen vía volumes de Docker Compose.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencias primero (capa cacheable).
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv \
    && uv sync --frozen --no-dev

# Código de la aplicación.
COPY app ./app
RUN mkdir -p data uploads

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8100

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100"]
