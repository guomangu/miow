const EARTH_RADIUS_KM = 6371.0088

export interface GeoPoint {
  latitude: number
  longitude: number
}

function toRad(deg: number): number {
  return (deg * Math.PI) / 180
}

/**
 * Distance geodesique WGS 84 (formule de Haversine) en kilometres.
 */
export function haversineKm(a: GeoPoint, b: GeoPoint): number {
  const dLat = toRad(b.latitude - a.latitude)
  const dLng = toRad(b.longitude - a.longitude)
  const phi1 = toRad(a.latitude)
  const phi2 = toRad(b.latitude)

  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(phi1) * Math.cos(phi2) * Math.sin(dLng / 2) ** 2
  const c = 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h))
  return Math.round(EARTH_RADIUS_KM * c * 100) / 100
}

/**
 * Determine si un buffer circulaire depasse la frontiere administrative locale (NUTS/code).
 */
export function needsNeighborZones(distanceToBorderKm: number, radiusKm: number): boolean {
  if (!Number.isFinite(distanceToBorderKm) || !Number.isFinite(radiusKm)) return false
  return distanceToBorderKm <= Math.max(0, radiusKm)
}

/**
 * Fusionne sans doublons les zones administratives (pays/NUTS) touchees par le rayon.
 */
export function mergeZoneCodes(primaryZones: readonly string[], neighborZones: readonly string[]): string[] {
  const unique = new Set<string>()
  for (const code of [...primaryZones, ...neighborZones]) {
    const clean = code.trim().toUpperCase()
    if (clean) unique.add(clean)
  }
  return [...unique]
}

/**
 * Decoupe une liste d'identifiants externes en lots bornes (Batch Hydration).
 */
export function chunkBatchIds<T>(items: readonly T[], batchSize = 20): T[][] {
  const size = Math.max(1, Math.trunc(batchSize))
  const chunks: T[][] = []
  for (let i = 0; i < items.length; i += size) {
    chunks.push(items.slice(i, i + size))
  }
  return chunks
}
