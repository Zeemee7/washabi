FROM python:3.13-alpine

ARG WASHABI_VERSION=dev

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WASHABI_DATA_DIR=/app/data \
    WASHABI_VERSION=${WASHABI_VERSION}

WORKDIR /app

COPY index.html styles.css app.js ./
COPY assets/ assets/
COPY scripts/server.py scripts/sync_playnite.py scripts/
RUN addgroup -S washabi \
    && adduser -S -G washabi -u 10001 washabi \
    && mkdir -p /app/data \
    && chown -R washabi:washabi /app

VOLUME ["/app/data"]
EXPOSE 80

USER washabi
CMD ["python3", "scripts/server.py", "--host", "0.0.0.0", "--port", "80", "--data-dir", "/app/data"]
