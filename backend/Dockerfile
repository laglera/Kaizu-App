FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Las dependencias se instalan antes de copiar el código: cambiar una línea de app/
# no invalida la capa de dependencias.
COPY pyproject.toml README.md ./
RUN pip install --upgrade pip && pip install .

COPY alembic.ini arrancar.sh ./
COPY alembic ./alembic
COPY app ./app
RUN chmod +x arrancar.sh

# Usuario sin privilegios
RUN useradd --create-home --uid 1000 kaizu && chown -R kaizu:kaizu /app
USER kaizu

EXPOSE 8000

# El proceso web y el worker comparten imagen y se distinguen por el comando
# (docker-compose y el hosting sobrescriben esto en el servicio `worker`).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
