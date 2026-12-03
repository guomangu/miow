#!/usr/bin/env node
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '../..')
const FIXTURES_DIR = path.join(ROOT_DIR, 'fixtures')
const HOST = process.env.MOCK_API_HOST || '127.0.0.1'
const PORT = Number(process.env.MOCK_API_PORT || 3999)

function sendJson(res, statusCode, payload) {
  const body = typeof payload === 'string' ? payload : JSON.stringify(payload)
  res.writeHead(statusCode, { 'content-type': 'application/json; charset=utf-8' })
  res.end(body)
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || '/', `http://${HOST}:${PORT}`)

  if (req.method === 'GET' && url.pathname === '/health') {
    sendJson(res, 200, { status: 'ok' })
    return
  }

  const match = url.pathname.match(/^\/v1\/([a-zA-Z0-9_-]+)$/)
  if (req.method === 'GET' && match) {
    const source = match[1]
    const fixturePath = path.resolve(FIXTURES_DIR, source, 'sample_response.json')
    if (!fixturePath.startsWith(FIXTURES_DIR + path.sep) || !fs.existsSync(fixturePath)) {
      sendJson(res, 404, { error: 'fixture_not_found', source })
      return
    }
    try {
      const raw = fs.readFileSync(fixturePath, 'utf-8')
      JSON.parse(raw)
      sendJson(res, 200, raw)
    } catch {
      sendJson(res, 500, { error: 'invalid_fixture_json', source })
    }
    return
  }

  sendJson(res, 404, { error: 'not_found' })
})

server.listen(PORT, HOST, () => {
  console.log(`[mock-api] http://${HOST}:${PORT} (fixtures=${FIXTURES_DIR})`)
})

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => server.close(() => process.exit(0)))
}
