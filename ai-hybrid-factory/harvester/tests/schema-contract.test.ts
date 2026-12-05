import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { invalidateSpatialCacheForPoints } from '../src/db/cache-invalidation.js'
import * as schema from '../src/db/schema.js'
import { encodeGeohash6, haversineKm } from '../src/core/spatial-buffer.js'

describe('shared-db export contract (harvester)', () => {
  it('exposes the canonical Drizzle tables through the shared schema bridge', () => {
    assert.ok(schema.externalApiCache)
    assert.ok(schema.locations)
    assert.equal(schema.externalApiCache.source.name, 'source')
    assert.equal(schema.locations.externalId.name, 'external_id')
    assert.ok(schema.locations.geom)
  })

  it('keeps GeoHash-6 and WGS 84 helpers deterministic', () => {
    assert.equal(encodeGeohash6(48.8566, 2.3522), 'u09tvw')
    const distance = haversineKm({ latitude: 48.5734, longitude: 7.7521 }, { latitude: 48.5712, longitude: 7.8124 })
    assert.ok(distance > 4 && distance < 6)
  })

  it('invalidates only the GeoHash-6 cells impacted by harvested points', async () => {
    const captured: string[] = []
    const tx = {
      delete: () => ({
        where: async () => {
          captured.push('where')
          return undefined
        },
      }),
    }
    const cells = await invalidateSpatialCacheForPoints(tx, [{ latitude: 48.8566, longitude: 2.3522 }])
    assert.ok(cells.includes('u09tvw'))
    assert.equal(captured.length, 1)

    const empty = await invalidateSpatialCacheForPoints(tx, [])
    assert.deepEqual(empty, [])
    assert.equal(captured.length, 1)
  })
})
