# Ava — Real-English Studio · imagen web
FROM python:3.14-slim

LABEL org.opencontainers.image.title="Ava — Real-English Studio" \
      org.opencontainers.image.description="Estudio de inglés real con lecciones, coach y voz neural." \
      org.opencontainers.image.version="2.0.0"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONSAFEPATH=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/ava \
    AVA_ALLOW_REMOTE=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY core ./core
COPY vendor ./vendor
COPY ava.py ./

RUN mkdir -p /app/data /home/ava \
    && chown -R 1000:1000 /app/data /home/ava

USER 1000:1000

EXPOSE 8777

CMD ["python3", "app/server.py", "--host", "0.0.0.0", "--port", "8777"]
