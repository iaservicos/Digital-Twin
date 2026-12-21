# Digital Twin (Brilha+) — Backend API unificada (Red Hat UBI 9, não-root UID 1001, porta 8080)
# Build context: raiz do repositório (`docker build -f backend/Dockerfile .`)
FROM registry.access.redhat.com/ubi9/python-312 AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1 \
    TMPDIR=/tmp

# A imagem sclorg ubi9/python-312 já traz o usuário default UID 1001 (NÃO executar useradd -u 1001).
WORKDIR /app

COPY --chown=1001:0 backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY --chown=1001:0 backend/ ./backend/
COPY --chown=1001:0 database/migrations/ ./database/migrations/

# Remove diretórios de teste e cache da imagem de produção
RUN rm -rf /app/backend/tests /app/backend/.pytest_cache /app/backend/.ruff_cache

USER 1001

EXPOSE 8080

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
