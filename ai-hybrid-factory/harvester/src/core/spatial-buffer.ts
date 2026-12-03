const EARTH_RADIUS_KM = 6371.0088
const GEOHASH_BASE32 = '0123456789bcdefghjkmnpqrstuvwxyz'

export interface GeoPoint {
  latitude: number
  longitude: number
}

function toRad(deg: number): number {
  return (deg * Math.PI) / 180
}

/** Distance geodesique WGS 84 (formule de Haversine) en kilometres. */
export function haversineKm(a: GeoPoint, b: GeoPoint): number {
  const dLat = toRad(b.latitude - a.latitude)
  const dLng = toRad(b.longitude - a.longitude)
  const phi1 = toRad(a.latitude)
  const phi2 = toRad(b.latitude)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(phi1) * Math.cos(phi2) * Math.sin(dLng / 2) ** 2
  const c = 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h))
  return Math.round(EARTH_RADIUS_KM * c * 100) / 100
}

/** Determine si un buffer circulaire depasse la frontiere administrative locale (NUTS/code). */
export function needsNeighborZones(distanceToBorderKm: number, radiusKm: number): boolean {
  if (!Number.isFinite(distanceToBorderKm) || !Number.isFinite(radiusKm)) return false
  return distanceToBorderKm <= Math.max(0, radiusKm)
}

/** Fusionne sans doublons les zones administratives (pays/NUTS) touchees par le rayon. */
export function mergeZoneCodes(primaryZones: readonly string[], neighborZones: readonly string[]): string[] {
  const unique = new Set<string>()
  for (const code of [...primaryZones, ...neighborZones]) {
    const clean = code.trim().toUpperCase()
    if (clean) unique.add(clean)
  }
  return [...unique]
}

/** Decoupe une liste d'identifiants externes en lots bornes (Batch Hydration). */
export function chunkBatchIds<T>(items: readonly T[], batchSize = 20): T[][] {
  const size = Math.max(1, Math.trunc(batchSize))
  const chunks: T[][] = []
  for (let i = 0; i < items.length; i += size) {
    chunks.push(items.slice(i, i + size))
  }
  return chunks
}

/** Encode une coordonnee WGS 84 en cellule GeoHash-6 pour invalidation locale isolee. */
export function encodeGeohash6(latitude: number, longitude: number): string {
  let latRange: [number, number] = [-90, 90]
  let lngRange: [number, number] = [-180, 180]
  let isEven = true
  let bit = 0
  let ch = 0
  let hash = ''
  while (hash.length < 6) {
    if (isEven) {
      const mid = (lngRange[0] + lngRange[1]) / 2
      if (longitude >= mid) { ch = (ch << 1) | 1; lngRange[0] = mid } else { ch <<= 1; lngRange[1] = mid }
    } else {
      const mid = (latRange[0] + latRange[1]) / 2
      if (latitude >= mid) { ch = (ch << 1) | 1; latRange[0] = mid } else { ch <<= 1; latRange[1] = mid }
    }
    isEven = !isEven
    bit += 1
    if (bit === 5) { hash += GEOHASH_BASE32[ch]; bit = 0; ch = 0 }
  }
  return hash
}

/** Calcule les cellules GeoHash-6 impactees par un point WGS 84 (centre + 8 voisines ~1.2km). */
export function spatialCellsForPoint(latitude: number, longitude: number): string[] {
  const dLat = 0.006
  const dLng = 0.011
  const cells = new Set<string>()
  for (const latOff of [-dLat, 0, dLat]) {
    for (const lngOff of [-dLng, 0, dLng]) {
      const lat = Math.max(-90, Math.min(90, latitude + latOff))
      const lng = ((longitude + lngOff + 540) % 360) - 180
      cells.add(encodeGeohash6(lat, lng))
    }
  }
  return [...cells]
}
