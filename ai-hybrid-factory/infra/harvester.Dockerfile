FROM docker.io/node:22-alpine

WORKDIR /app

COPY harvester/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi \
 && (cat package.json; [ -f package-lock.json ] && cat package-lock.json || true) | sha256sum | awk '{print $1}' > node_modules/.deps-hash

COPY harvester/tsconfig.json ./
COPY harvester/src ./src
COPY harvester/docker-entrypoint.sh ./docker-entrypoint.sh
RUN chmod +x ./docker-entrypoint.sh
COPY backend/src/db ./shared-db

EXPOSE 3001

CMD ["npm", "run", "dev"]
