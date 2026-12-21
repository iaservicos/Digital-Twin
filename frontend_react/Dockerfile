# Digital Twin (Brilha+) — Frontend multi-módulo (/brilha-mais/)
# Multi-stage Red Hat UBI 9: build estático + nginx não-root (UID 1001, porta 8080)
FROM registry.access.redhat.com/ubi9/nodejs-20 AS build

WORKDIR /opt/app-root/src

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN npm run build

FROM registry.access.redhat.com/ubi9/nginx-124

# A imagem sclorg ubi9/nginx-124 já traz UID 1001 (NÃO executar useradd).
# Docroot padrão da sclorg: /opt/app-root/src
COPY --from=build /opt/app-root/src/dist /opt/app-root/src/brilha-mais
COPY nginx.conf /etc/nginx/nginx.conf
COPY nginx-security-headers.conf /etc/nginx/security-headers.conf

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
