import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { buildSpatialCacheKey, encodeGeohash } from '../../backend/src/lib/geohash.ts'
import { buildOpenApiSpec } from '../../backend/src/lib/openapi.ts'
import { Theme } from '../../frontend/src/constants/theme.ts'
import { agentProps, emitAgentEvent } from '../../frontend/src/lib/agent-events.ts'
import { enqueueOfflineAction, flushOfflineQueue, readOfflineQueue, type StorageLike } from '../../frontend/src/lib/offline-queue.ts'
import { chunkBatchIds, haversineKm, mergeZoneCodes, needsNeighborZones } from '../../harvester/src/core/spatial-buffer.ts'

describe('Backend GeoHash-6 & OpenAPI contracts', () => {
  it('encodes WGS 84 coordinates to deterministic GeoHash-6 keys', () => {
    const hash = encodeGeohash(48.8566, 2.3522, 6)
    assert.equal(hash.length, 6)
    assert.equal(hash, 'u09tvw')
    const key1 = buildSpatialCacheKey(48.8566, 2.3522, 30, 'example', 'Paris', 20, 0)
    const key2 = buildSpatialCacheKey(48.8567, 2.3523, 30, 'EXAMPLE', ' paris ', 20, 0)
    assert.equal(key1, key2)
    assert.throws(() => encodeGeohash(95, 2.35), RangeError)
  })

  it('publishes complete OpenAPI 3.1 contract paths', () => {
    const spec = buildOpenApiSpec()
    assert.equal(spec.openapi, '3.1.0')
    assert.ok('/api/locations' in spec.paths)
    assert.ok('/api/harvest/{adapter}' in spec.paths)
    assert.ok('/api/harvest/{adapter}/batch' in spec.paths)
  })
})

describe('Harvester spatial buffer & batching', () => {
  it('computes Haversine distances, border buffers and batch chunks', () => {
    const d = haversineKm({ latitude: 48.5734, longitude: 7.7521 }, { latitude: 48.5712, longitude: 7.8124 })
    assert.ok(d > 4 && d < 6)
    assert.equal(needsNeighborZones(4.5, 10), true)
    assert.equal(needsNeighborZones(15, 10), false)
    assert.deepEqual(mergeZoneCodes(['frf11'], ['de131', 'FRF11']), ['FRF11', 'DE131'])
    assert.deepEqual(chunkBatchIds(['a', 'b', 'c', 'd', 'e'], 2), [['a', 'b'], ['c', 'd'], ['e']])
  })
})

describe('Frontend Agent-First DOM & Offline-First queue', () => {
  it('builds agent attributes and emits standard CustomEvent payload', () => {
    const props = agentProps('search-locations', 'locations', true) as Record<string, unknown>
    assert.equal(props.testID, 'search-locations:locations')
    assert.equal(props['aria-busy'], true)
    assert.deepEqual(props.dataSet, { agentAction: 'search-locations', agentContext: 'locations' })

    const ev = emitAgentEvent('enqueue-harvest', 'success', 'example', 'Accepted')
    assert.equal(ev.action, 'enqueue-harvest')
    assert.equal(ev.status, 'success')
  })

  it('queues mutations offline and flushes them in order when online', async () => {
    const backing = new Map<string, string>()
    const store: StorageLike = {
      getItem: (k) => backing.get(k) ?? null,
      setItem: (k, v) => {
        backing.set(k, v)
      },
    }
    enqueueOfflineAction('http://localhost:3000/api/harvest/example', 'POST', { externalId: '1' }, store)
    enqueueOfflineAction('http://localhost:3000/api/harvest/example', 'POST', { externalId: '2' }, store)
    assert.equal(readOfflineQueue(store).length, 2)

    const seen: string[] = []
    const mockFetch = (async (_url: unknown, init?: { body?: unknown }) => {
      seen.push(String(init?.body ?? ''))
      return new Response(JSON.stringify({ status: 'accepted' }), { status: 202 })
    }) as unknown as typeof fetch

    const res = await flushOfflineQueue(mockFetch, store)
    assert.deepEqual(res, { flushed: 2, remaining: 0 })
    assert.equal(seen.length, 2)
    assert.equal(readOfflineQueue(store).length, 0)
  })

  it('defines coherent Aero luminous Theme tokens', () => {
    assert.ok(Theme.colors.textPrimary.startsWith('#'))
    assert.ok(Theme.radius.pill >= 999)
    assert.ok(Theme.spacing.lg > Theme.spacing.sm)
  })
})
