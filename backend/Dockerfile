# ==============================================================================
# Backend Digital Twin — imagem base Red Hat UBI 9 (padrão corporativo)
# Contexto de build: raiz do repositório (docker build -f backend/Dockerfile .)
# A imagem UBI já roda como UID 1001 (grupo 0), com o virtualenv em /opt/app-root gravável por esse usuário.
# ==============================================================================
FROM registry.access.redhat.com/ubi9/python-312:latest

# Desativa buffer para logs em tempo real e impede gravação de bytecode .pyc
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/opt/app-root/src

WORKDIR /opt/app-root/src

# Dependências Python fixadas (camada separada para aproveitar o cache)
COPY --chown=1001:0 backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Código-fonte da aplicação e migrações do banco (o executor busca ./database/migrations)
COPY --chown=1001:0 backend ./backend
COPY --chown=1001:0 database/migrations ./database/migrations

USER 1001

EXPOSE 8080

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
