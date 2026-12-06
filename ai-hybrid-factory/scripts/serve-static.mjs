#!/usr/bin/env node
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const DIST_DIR = path.resolve(process.env.FRONTEND_DIST_DIR || path.join(ROOT_DIR, 'frontend', 'dist'))
const PORT = Number(process.env.PORT || 8081)
const HOST = process.env.HOST || '0.0.0.0'
const API_BASE =
  process.env.RS_API_BASE_URL ||
  process.env.EXPO_PUBLIC_API_URL ||
  `http://localhost:${process.env.API_PORT || 3000}`

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
}

function injectRuntimeConfig(html) {
  const script = `<script>window.__RS_API_BASE_URL__=${JSON.stringify(API_BASE)};window.RS_API_BASE_URL=window.__RS_API_BASE_URL__;</script>`
  if (html.includes('</head>')) {
    return html.replace('</head>', `${script}</head>`)
  }
  return script + html
}

function fallbackHtml() {
  return injectRuntimeConfig(`<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Universal Stack Hybrid Factory</title>
</head>
<body>
  <main style="font-family:system-ui,sans-serif;max-width:640px;margin:48px auto;padding:24px;">
    <h1>Universal Stack Hybrid Factory</h1>
    <p>Serveur statique actif. Construire Expo Web via <code>npm run build -w frontend</code>.</p>
  </main>
</body>
</html>`)
}

function isInsideDist(candidate) {
  return candidate === DIST_DIR || candidate.startsWith(`${DIST_DIR}${path.sep}`)
}

function isRealPathInsideDist(candidate) {
  try {
    const realDist = fs.realpathSync(DIST_DIR)
    const realCandidate = fs.realpathSync(candidate)
    return realCandidate === realDist || realCandidate.startsWith(`${realDist}${path.sep}`)
  } catch {
    return false
  }
}

const server = http.createServer((req, res) => {
  const reqUrl = new URL(req.url || '/', `http://127.0.0.1:${PORT}`)
  if (reqUrl.pathname === '/health') {
    res.writeHead(200, { 'content-type': 'application/json; charset=utf-8' })
    res.end(JSON.stringify({ status: 'ok', service: 'frontend', apiBaseUrl: API_BASE }))
    return
  }

  let relPath
  try {
    relPath = decodeURIComponent(reqUrl.pathname).replace(/^\/+/, '')
  } catch {
    res.writeHead(400, { 'content-type': 'text/plain; charset=utf-8' })
    res.end('Bad request')
    return
  }
  const routePath = relPath.replace(/\/+$/, '')
  let candidate = path.resolve(DIST_DIR, routePath || 'index.html')
  if (!isInsideDist(candidate)) {
    res.writeHead(403, { 'content-type': 'text/plain; charset=utf-8' })
    res.end('Forbidden')
    return
  }

  if (routePath && !path.extname(routePath)) {
    const htmlCandidate = path.resolve(DIST_DIR, `${routePath}.html`)
    if (!isInsideDist(htmlCandidate)) {
      res.writeHead(403, { 'content-type': 'text/plain; charset=utf-8' })
      res.end('Forbidden')
      return
    }
    if (fs.existsSync(htmlCandidate) && fs.statSync(htmlCandidate).isFile()) candidate = htmlCandidate
  }

  if (fs.existsSync(candidate) && fs.statSync(candidate).isDirectory()) {
    candidate = path.join(candidate, 'index.html')
  }

  if (!fs.existsSync(candidate) || !fs.statSync(candidate).isFile()) {
    const spaEntry = path.join(DIST_DIR, 'index.html')
    if (fs.existsSync(spaEntry)) {
      if (!isRealPathInsideDist(spaEntry)) {
        res.writeHead(403, { 'content-type': 'text/plain; charset=utf-8' })
        res.end('Forbidden')
        return
      }
      const html = injectRuntimeConfig(fs.readFileSync(spaEntry, 'utf-8'))
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' })
      res.end(html)
      return
    }
    res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' })
    res.end(fallbackHtml())
    return
  }

  if (!isRealPathInsideDist(candidate)) {
    res.writeHead(403, { 'content-type': 'text/plain; charset=utf-8' })
    res.end('Forbidden')
    return
  }

  const ext = path.extname(candidate).toLowerCase()
  const mime = MIME[ext] || 'application/octet-stream'
  if (ext === '.html') {
    const html = injectRuntimeConfig(fs.readFileSync(candidate, 'utf-8'))
    res.writeHead(200, { 'content-type': mime })
    res.end(html)
    return
  }
  res.writeHead(200, { 'content-type': mime })
  fs.createReadStream(candidate).pipe(res)
})

server.listen(PORT, HOST, () => {
  console.log(`[serve-static] http://${HOST}:${PORT} (dist=${DIST_DIR}, api=${API_BASE})`)
})

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => server.close(() => process.exit(0)))
}
