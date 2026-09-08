#!/bin/sh
# Arranque del proceso web en un hosting.
#
# Existe porque el comando de arranque no siempre pasa por un shell: Render, por
# ejemplo, parte la línea por espacios y ejecuta el primer trozo, así que un
# `alembic upgrade head && uvicorn ...` acaba con alembic recibiendo `&&` como
# argumento. Un script lo hace igual de explícito y funciona en cualquiera de los tres
# sitios donde puede correr esta imagen.
#
# Las migraciones van aquí y no en un paso aparte porque el plan gratuito no ofrece
# comandos de pre-despliegue. Las dos primeras órdenes son idempotentes: `upgrade head`
# no hace nada si la base ya está al día, y el sembrado del catálogo actualiza en vez de
# duplicar.
set -e

alembic upgrade head
python -m app.db.seed

# `exec` para que uvicorn herede el PID 1 y reciba las señales del contenedor: sin esto,
# un reinicio del hosting espera treinta segundos a que muera algo que nadie ha avisado.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
