import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { createApp } from '../../backend/src/app.js'
import { parseCorsOrigins, parsePort, redisConnection } from '../../backend/src/lib/env.js'
import { jobId, queueName } from '../../backend/src/lib/queue.js'
import { RawPlaceSchema } from '../../harvester/src/adapters/example.adapter.js'
import { AdapterError, requireBaseUrl } from '../../harvester/src/core/base-adapter.js'
import { fetchJson, HttpError } from '../../harvester/src/core/http-client.js'

describe('backend Hono local-first & async 202', () => {
  it('validates env helpers and deterministic SHA1 jobId', () => {
    assert.equal(parsePort(undefined, 3000), 3000)
    assert.equal(parsePort('3010', 3000), 3010)
    assert.throws(() => parsePort('0', 3000))
    assert.deepEqual(parseCorsOrigins('http://localhost:8081/'), ['http://localhost:8081'])
    assert.deepEqual(redisConnection('redis://127.0.0.1:6379/1'), { host: '127.0.0.1', port: 6379, db: 1 })
    assert.equal(queueName('example'), 'harvest-example')
    assert.equal(jobId('example', { externalId: '1' }, 60_000), jobId('example', { externalId: '1' }, 119_999))
    assert.notEqual(jobId('example', { externalId: '1' }, 60_000), jobId('example', { externalId: '1' }, 120_000))
  })

  it('returns 202 Accepted without external HTTP call on POST /api/harvest/:adapter', async () => {
    const app = createApp({
      harvest: {
        enqueue: async (adapter, payload) => ({ queue: `harvest-${adapter}`, jobId: `sha1-${payload.externalId}` }),
      },
    })
    const res = await app.request('/api/harvest/example', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ externalId: 'example-place-001' }),
    })
    assert.equal(res.status, 202)
    const body = (await res.json()) as { status: string; queue: string; jobId: string }
    assert.equal(body.status, 'accepted')
    assert.equal(body.queue, 'harvest-example')
    assert.equal(body.jobId, 'sha1-example-place-001')
  })

  it('exposes /openapi.json and accepts batch harvest 202 Accepted', async () => {
    const app = createApp({
      harvest: {
        enqueue: async (adapter, payload) => ({ queue: `harvest-${adapter}`, jobId: `sha1-${payload.externalId}` }),
      },
    })
    const specRes = await app.request('/openapi.json')
    assert.equal(specRes.status, 200)
    const spec = (await specRes.json()) as { openapi: string }
    assert.equal(spec.openapi, '3.1.0')

    const batchRes = await app.request('/api/harvest/example/batch', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ items: [{ externalId: 'a' }, { externalId: 'b' }] }),
    })
    assert.equal(batchRes.status, 202)
    const batchBody = (await batchRes.json()) as { status: string; count: number }
    assert.equal(batchBody.status, 'accepted')
    assert.equal(batchBody.count, 2)
  })

  it('returns /health 200 ok or 503 degraded, structured 404/400 errors and /api/locations', async () => {
    const okApp = createApp({
      health: { checkDb: async () => true, checkRedis: async () => true },
      locations: {
        queryLocations: async () => ({ items: [], total: 0, cacheHit: false }),
        findLocationWithFreshness: async () => null,
      },
    })
    assert.equal((await okApp.request('/health')).status, 200)
    assert.equal((await okApp.request('/api/locations?lat=48.85&lng=2.35')).status, 200)
    const missingLoc = await okApp.request('/api/locations/example/missing')
    assert.equal(missingLoc.status, 404)
    const badGeo = await okApp.request('/api/locations?lat=48.85')
    assert.equal(badGeo.status, 400)

    const downApp = createApp({
      health: { checkDb: async () => false, checkRedis: async () => true },
    })
    assert.equal((await downApp.request('/health')).status, 503)
  })

  it('enforces Bearer AUTH_SECRET, sliding rate limit, X-Request-Id and /api/cache routes', async () => {
    const app = createApp({
      authSecret: 'super-secret-token',
      authRequired: true,
      rateLimitMax: 2,
      harvest: {
        enqueue: async (adapter, payload) => ({ queue: `harvest-${adapter}`, jobId: `sha1-${payload.externalId}` }),
      },
      cache: {
        getCacheStats: async () => ({ total: 5, spatial: 3 }),
        purgeExpiredCache: async () => 2,
      },
    })

    const unauth = await app.request('/api/harvest/example', {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-request-id': 'req-trace-001' },
      body: JSON.stringify({ externalId: '1' }),
    })
    assert.equal(unauth.status, 401)
    assert.equal(unauth.headers.get('x-request-id'), 'req-trace-001')

    const authed = await app.request('/api/harvest/example', {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: 'Bearer super-secret-token' },
      body: JSON.stringify({ externalId: '2' }),
    })
    assert.equal(authed.status, 202)

    const limited = await app.request('/api/harvest/example', {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: 'Bearer super-secret-token' },
      body: JSON.stringify({ externalId: '3' }),
    })
    assert.equal(limited.status, 429)

    const statsRes = await app.request('/api/cache/stats')
    assert.equal(statsRes.status, 200)
    assert.deepEqual(await statsRes.json(), { total: 5, spatial: 3 })
  })
})

describe('harvester ACL Zod, WGS 84 bounds & graceful degradation', () => {
  it('enforces WGS 84 coordinate bounds and fails cleanly when upstream is unreachable', async () => {
    assert.throws(() => RawPlaceSchema.parse({ id: '1', label: 'Bad', latitude: 95, longitude: 2 }))
    const valid = RawPlaceSchema.parse({ id: '1', label: 'Paris', latitude: 48.85, longitude: 2.35 })
    assert.equal(valid.label, 'Paris')

    delete process.env.TEST_MISSING_URL
    assert.throws(() => requireBaseUrl('TEST_MISSING_URL'), AdapterError)

    await assert.rejects(
      () => fetchJson('http://127.0.0.1:3998/v1/example', { attempts: 1, timeoutMs: 300 }),
      (err: unknown) => err instanceof Error || err instanceof HttpError
    )
  })
})
