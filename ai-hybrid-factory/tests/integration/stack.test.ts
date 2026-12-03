import assert from 'node:assert/strict'
import { describe, it } from 'node:test'

const apiPort = process.env.API_PORT || '3000'
const harvesterPort = process.env.HARVESTER_PORT || '3001'
const webPort = process.env.PORT || '8081'

describe('Fedora Podman stack integration (ports dynamiques)', () => {
  it('exposes healthy /health endpoints on backend, harvester and frontend', async () => {
    const [apiRes, harvRes, webRes] = await Promise.all([
      fetch(`http://127.0.0.1:${apiPort}/health`),
      fetch(`http://127.0.0.1:${harvesterPort}/health`),
      fetch(`http://127.0.0.1:${webPort}/health`),
    ])

    assert.equal(apiRes.status, 200)
    const apiBody = (await apiRes.json()) as { status: string }
    assert.equal(apiBody.status, 'ok')

    assert.equal(harvRes.status, 200)
    const harvBody = (await harvRes.json()) as { status: string }
    assert.equal(harvBody.status, 'ok')

    assert.equal(webRes.status, 200)
    const webBody = (await webRes.json()) as { status: string }
    assert.equal(webBody.status, 'ok')
  })

  it('accepts async harvest enqueue (202 Accepted) and injects RS_API_BASE_URL in web HTML', async () => {
    const harvestRes = await fetch(`http://127.0.0.1:${apiPort}/api/harvest/example`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ externalId: 'example-place-001' }),
    })
    assert.equal(harvestRes.status, 202)
    const payload = (await harvestRes.json()) as { status: string; jobId: string }
    assert.equal(payload.status, 'accepted')
    assert.ok(payload.jobId.length > 0)

    const htmlRes = await fetch(`http://127.0.0.1:${webPort}/`)
    assert.equal(htmlRes.status, 200)
    const html = await htmlRes.text()
    assert.ok(html.includes('__RS_API_BASE_URL__'))

    const oaRes = await fetch(`http://127.0.0.1:${apiPort}/openapi.json`)
    assert.equal(oaRes.status, 200)
    const oaBody = (await oaRes.json()) as { openapi: string }
    assert.equal(oaBody.openapi, '3.1.0')
  })
})
