import { and, desc, eq, ilike, or, sql, type SQL } from 'drizzle-orm'
import { buildSpatialCacheKey } from '../lib/geohash.js'
import { getDb } from './client.js'
import { externalApiCache, locations } from './schema.js'
import { getCachedSpatialSearch, purgeExpiredCache, setCachedSpatialSearch } from './spatial-cache.js'

export interface LocationsFilter {
  q?: string
  source?: string
  lat?: number
  lng?: number
  radiusKm: number
  limit: number
  offset: number
}

const PURGE_INTERVAL_MS = Math.max(1, Number(process.env.CACHE_PURGE_INTERVAL_MIN || 15)) * 60 * 1000
let lastLazyPurgeAt = 0

const locationColumns = {
  id: locations.id,
  source: locations.source,
  externalId: locations.externalId,
  title: locations.title,
  description: locations.description,
  latitude: locations.latitude,
  longitude: locations.longitude,
  updatedAt: locations.updatedAt,
}

export function escapeLikePattern(raw: string): string {
  return raw.replace(/[\\%_]/g, '\\$&')
}

function maybePurgeExpiredCache(): void {
  const now = Date.now()
  if (now - lastLazyPurgeAt < PURGE_INTERVAL_MS) return
  lastLazyPurgeAt = now
  void purgeExpiredCache(new Date(now)).catch(() => {})
}

/** Recherche des entites geolocalisees avec cache deterministe GeoHash-6 (TTL 24h). */
export async function queryLocations(filter: LocationsFilter) {
  maybePurgeExpiredCache()
  const hasGeo = filter.lat !== undefined && filter.lng !== undefined
  const cacheKey = hasGeo
    ? buildSpatialCacheKey(filter.lat!, filter.lng!, filter.radiusKm, filter.source, filter.q, filter.limit, filter.offset)
    : null

  if (cacheKey) {
    const hit = await getCachedSpatialSearch<Record<string, unknown>>(cacheKey).catch(() => null)
    if (hit) return { ...hit, cacheHit: true }
  }

  const conditions: SQL[] = []
  if (filter.source) conditions.push(eq(locations.source, filter.source))
  if (filter.q) {
    const pattern = `%${escapeLikePattern(filter.q)}%`
    conditions.push(or(ilike(locations.title, pattern), ilike(locations.description, pattern))!)
  }

  const ref = hasGeo ? sql`ST_SetSRID(ST_MakePoint(${filter.lng}, ${filter.lat}), 4326)` : null
  if (hasGeo && ref) {
    conditions.push(sql`${locations.geom} IS NOT NULL`)
    conditions.push(sql`ST_DWithin(${locations.geom}::geography, ${ref}::geography, ${filter.radiusKm * 1000})`)
  }

  const where = conditions.length > 0 ? and(...conditions) : undefined
  const distanceMeters =
    hasGeo && ref ? sql<number>`ROUND(ST_DistanceSphere(${locations.geom}, ${ref}))::double precision` : sql<null>`NULL`

  const [items, countRows] = await Promise.all([
    getDb()
      .select({ ...locationColumns, distanceMeters })
      .from(locations)
      .where(where)
      .orderBy(hasGeo && ref ? sql`ST_DistanceSphere(${locations.geom}, ${ref}) ASC` : desc(locations.updatedAt))
      .limit(filter.limit)
      .offset(filter.offset),
    getDb().select({ count: sql<number>`count(*)::int` }).from(locations).where(where),
  ])

  const result = { items, total: countRows[0]?.count ?? 0, cacheHit: false }
  if (cacheKey) await setCachedSpatialSearch(cacheKey, { items: result.items, total: result.total }).catch(() => {})
  return result
}

export async function findLocationWithFreshness(source: string, externalId: string) {
  const [item] = await getDb().select(locationColumns).from(locations)
    .where(and(eq(locations.source, source), eq(locations.externalId, externalId))).limit(1)
  if (!item) return null

  const [cache] = await getDb()
    .select({ fetchedAt: externalApiCache.fetchedAt, expiresAt: externalApiCache.expiresAt, status: externalApiCache.status })
    .from(externalApiCache).where(eq(externalApiCache.cacheKey, `${source}:${externalId}`)).limit(1)

  const freshness = !cache ? 'unknown' : cache.expiresAt && cache.expiresAt.getTime() <= Date.now() ? 'stale' : 'fresh'
  return { item, freshness, cache: cache ?? null }
}
