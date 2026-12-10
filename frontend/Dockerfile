# syntax=docker/dockerfile:1
# Bases multi-arquitectura (amd64 + arm64).

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# --- Desarrollo: servidor de Vite ---
FROM deps AS dev
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev"]

# --- Build estático ---
FROM deps AS build
COPY . .
RUN npm run build

# --- Producción: nginx sin privilegios ---
FROM nginxinc/nginx-unprivileged:1.27-alpine AS prod
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY seguridad.conf proxy_api.conf /etc/nginx/fluxus/
COPY real_ip/ /etc/nginx/real_ip/
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
