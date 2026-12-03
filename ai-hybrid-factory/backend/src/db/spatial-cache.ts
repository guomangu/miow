import { and, eq, gt, isNotNull, like, lt, or, sql } from 'drizzle-orm'
import { getDb } from './client.js'
import { externalApiCache } from './schema.js'

export const SPATIAL_CACHE_SOURCE = 'spatial-geohash6'
export const SPATIAL_CACHE_TTL_MS = Math.max(1, Number(process.env.SPATIAL_CACHE_TTL_HOURS || 24)) * 60 * 60 * 1000

export interface CachedSpatialPayload<T> {
  items: T[]
  total: number
}

/** Lit un snapshot spatial non expire (regle 24h) pour la cellule GeoHash-6. */
export async function getCachedSpatialSearch<T>(
  cacheKey: string,
  now = new Date()
): Promise<CachedSpatialPayload<T> | null> {
  const [row] = await getDb()
    .select({ payload: externalApiCache.payload })
    .from(externalApiCache)
    .where(
      and(
        eq(externalApiCache.cacheKey, cacheKey),
        eq(externalApiCache.source, SPATIAL_CACHE_SOURCE),
        gt(externalApiCache.expiresAt, now)
      )
    )
    .limit(1)

  if (!row || typeof row.payload !== 'object' || row.payload === null) return null
  const data = row.payload as Partial<CachedSpatialPayload<T>>
  if (!Array.isArray(data.items) || typeof data.total !== 'number') return null
  return { items: data.items, total: data.total }
}

/** Enregistre un snapshot spatial ordonne verrouille sur 24h (upsert idempotent). */
export async function setCachedSpatialSearch<T>(
  cacheKey: string,
  result: CachedSpatialPayload<T>,
  ttlMs = SPATIAL_CACHE_TTL_MS,
  now = new Date()
): Promise<void> {
  const expiresAt = new Date(now.getTime() + ttlMs)
  await getDb()
    .insert(externalApiCache)
    .values({ source: SPATIAL_CACHE_SOURCE, cacheKey, payload: result, fetchedAt: now, expiresAt, status: 'success' })
    .onConflictDoUpdate({
      target: externalApiCache.cacheKey,
      set: { payload: result, fetchedAt: now, expiresAt, status: 'success' },
    })
}

/** Invalide les snapshots GeoHash-6 impactes apres ingestion d'un lieu. */
export async function invalidateSpatialCacheForCells(cells: readonly string[]): Promise<number> {
  const prefixes = [...new Set(cells.map((c) => c.trim()).filter(Boolean))]
  if (prefixes.length === 0) return 0
  const filters = prefixes.map((cell) => like(externalApiCache.cacheKey, `geo6:${cell}:%`))
  const deleted = await getDb()
    .delete(externalApiCache)
    .where(and(eq(externalApiCache.source, SPATIAL_CACHE_SOURCE), or(...filters)))
    .returning({ id: externalApiCache.id })
  return deleted.length
}

/** Purge les entrees expirees du cache local. */
export async function purgeExpiredCache(now = new Date()): Promise<number> {
  const deleted = await getDb()
    .delete(externalApiCache)
    .where(and(isNotNull(externalApiCache.expiresAt), lt(externalApiCache.expiresAt, now)))
    .returning({ id: externalApiCache.id })
  return deleted.length
}

/** Retourne des statistiques legeres sur la table de cache (observabilite IA). */
export async function getCacheStats(): Promise<{ total: number; spatial: number }> {
  const [row] = await getDb()
    .select({
      total: sql<number>`count(*)::int`,
      spatial: sql<number>`count(*) FILTER (WHERE ${externalApiCache.source} = ${SPATIAL_CACHE_SOURCE})::int`,
    })
    .from(externalApiCache)
  return { total: row?.total ?? 0, spatial: row?.spatial ?? 0 }
}
