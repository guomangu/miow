FROM docker.io/node:22-alpine

WORKDIR /app

COPY backend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi \
 && (cat package.json; [ -f package-lock.json ] && cat package-lock.json || true) | sha256sum | awk '{print $1}' > node_modules/.deps-hash

COPY backend/ .

EXPOSE 3000

CMD ["npm", "run", "dev"]
