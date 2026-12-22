FROM python:3.12.16-slim-trixie
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --no-compile -r requirements.txt
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
# The photo folder belongs to shf, and so does a new volume mounted there
RUN useradd --system --uid 10001 shf && mkdir /photos && chown shf /photos
USER shf
EXPOSE 8000
# One process only: it is the single consumer of MQTT telemetry (C-05)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--ws-per-message-deflate", "false"]
