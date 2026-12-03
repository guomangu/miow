FROM docker.io/node:22-alpine

WORKDIR /app

COPY scripts/serve-static.mjs /app/scripts/serve-static.mjs
COPY frontend /app/frontend

ENV FRONTEND_DIST_DIR=/app/frontend/dist
EXPOSE 8081

CMD ["node", "/app/scripts/serve-static.mjs"]
