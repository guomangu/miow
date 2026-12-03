import { and, eq, like, or, type SQL } from 'drizzle-orm'
import { spatialCellsForPoint, type GeoPoint } from '../core/spatial-buffer.js'
import { externalApiCache } from './schema.js'

const SPATIAL_CACHE_SOURCE = 'spatial-geohash6'

/** Invalide les snapshots GeoHash-6 impactes par des lieux nouvellement collectes. */
export async function invalidateSpatialCacheForPoints(
  tx: { delete: (tbl: typeof externalApiCache) => { where: (cond: SQL | undefined) => PromiseLike<unknown> } },
  points: readonly GeoPoint[]
): Promise<string[]> {
  const cells = new Set<string>()
  for (const pt of points) {
    for (const cell of spatialCellsForPoint(pt.latitude, pt.longitude)) {
      cells.add(cell)
    }
  }
  if (cells.size === 0) return []
  const filters = [...cells].map((cell) => like(externalApiCache.cacheKey, `geo6:${cell}:%`))
  await tx.delete(externalApiCache).where(and(eq(externalApiCache.source, SPATIAL_CACHE_SOURCE), or(...filters)))
  return [...cells]
}
