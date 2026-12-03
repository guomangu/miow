import { sql } from 'drizzle-orm'
import { z } from 'zod'
import { requireBaseUrl, type BaseAdapter, type JobPayload } from '../core/base-adapter.js'
import { fetchJson } from '../core/http-client.js'
import { chunkBatchIds } from '../core/spatial-buffer.js'
import { invalidateSpatialCacheForPoints } from '../db/cache-invalidation.js'
import { getDb } from '../db/client.js'
import { externalApiCache, locations } from '../db/schema.js'

export const SOURCE = 'example'
const CACHE_TTL_MS = 24 * 60 * 60 * 1000

export const RawPlaceSchema = z.object({
  external_id: z.string().min(1).optional(),
  id: z.string().min(1),
  label: z.string().min(1),
  description: z.string().optional(),
  latitude: z.number().min(-90).max(90),
  longitude: z.number().min(-180).max(180),
})

export function pointWgs84(longitude: number, latitude: number) {
  return sql`ST_SetSRID(ST_MakePoint(${longitude}, ${latitude}), 4326)`
}

export async function upsertNormalizedPlaces(rawInputs: unknown[]): Promise<Array<{ source: string; externalId: string }>> {
  const parsed = rawInputs.map((item) => RawPlaceSchema.parse(item))
  const now = new Date()
  const expiresAt = new Date(now.getTime() + CACHE_TTL_MS)

  await getDb().transaction(async (tx) => {
    for (const raw of parsed) {
      const externalId = raw.external_id ?? raw.id
      await tx
        .insert(externalApiCache)
        .values({ source: SOURCE, cacheKey: `${SOURCE}:${externalId}`, payload: raw, fetchedAt: now, expiresAt, status: 'success' })
        .onConflictDoUpdate({
          target: externalApiCache.cacheKey,
          set: { payload: raw, fetchedAt: now, expiresAt, status: 'success' },
        })
      await tx
        .insert(locations)
        .values({
          source: SOURCE,
          externalId,
          title: raw.label,
          description: raw.description ?? null,
          latitude: raw.latitude,
          longitude: raw.longitude,
          geom: pointWgs84(raw.longitude, raw.latitude),
          updatedAt: now,
        })
        .onConflictDoUpdate({
          target: [locations.source, locations.externalId],
          set: {
            title: raw.label,
            description: raw.description ?? null,
            latitude: raw.latitude,
            longitude: raw.longitude,
            geom: pointWgs84(raw.longitude, raw.latitude),
            updatedAt: now,
          },
        })
    }
    await invalidateSpatialCacheForPoints(tx, parsed)
  })

  return parsed.map((raw) => ({ source: SOURCE, externalId: raw.external_id ?? raw.id }))
}

export async function upsertNormalizedPlace(rawInput: unknown): Promise<{ source: string; externalId: string }> {
  const [res] = await upsertNormalizedPlaces([rawInput])
  return res
}

export const exampleAdapter: BaseAdapter = {
  name: SOURCE,
  rateLimit: { max: 1, durationMs: 2_000 },
  concurrency: 1,

  async execute({ externalId }) {
    const base = requireBaseUrl('HARVESTER_EXAMPLE_URL')
    const raw = await fetchJson(`${base}/v1/${encodeURIComponent(SOURCE)}?external_id=${encodeURIComponent(externalId)}`)
    await upsertNormalizedPlace(raw)
  },

  async executeBatch(payloads: JobPayload[]) {
    const base = requireBaseUrl('HARVESTER_EXAMPLE_URL')
    for (const chunk of chunkBatchIds(payloads, 20)) {
      const raws = await Promise.all(
        chunk.map((item) => fetchJson(`${base}/v1/${encodeURIComponent(SOURCE)}?external_id=${encodeURIComponent(item.externalId)}`))
      )
      await upsertNormalizedPlaces(raws)
    }
  },
}
