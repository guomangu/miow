const BASE32 = '0123456789bcdefghjkmnpqrstuvwxyz'

export interface GeoBounds {
  minLat: number
  maxLat: number
  minLng: number
  maxLng: number
}

/**
 * Encode une coordonnee WGS 84 (latitude, longitude) en cellule GeoHash Base32.
 * Precision 6 ~= 1.2 km x 0.6 km, adaptee a la mutualisation du cache spatial 24h.
 */
export function encodeGeohash(latitude: number, longitude: number, precision = 6): string {
  if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) {
    throw new RangeError(`Latitude WGS 84 invalide : ${latitude}`)
  }
  if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
    throw new RangeError(`Longitude WGS 84 invalide : ${longitude}`)
  }
  const len = Math.max(1, Math.min(12, Math.trunc(precision)))

  let latRange: [number, number] = [-90, 90]
  let lngRange: [number, number] = [-180, 180]
  let isEven = true
  let bit = 0
  let ch = 0
  let hash = ''

  while (hash.length < len) {
    if (isEven) {
      const mid = (lngRange[0] + lngRange[1]) / 2
      if (longitude >= mid) {
        ch = (ch << 1) | 1
        lngRange[0] = mid
      } else {
        ch = ch << 1
        lngRange[1] = mid
      }
    } else {
      const mid = (latRange[0] + latRange[1]) / 2
      if (latitude >= mid) {
        ch = (ch << 1) | 1
        latRange[0] = mid
      } else {
        ch = ch << 1
        latRange[1] = mid
      }
    }
    isEven = !isEven
    bit += 1
    if (bit === 5) {
      hash += BASE32[ch]
      bit = 0
      ch = 0
    }
  }
  return hash
}

/**
 * Construit la cle deterministe de cache spatial (GeoHash-6 + rayon + filtres).
 */
export function buildSpatialCacheKey(
  latitude: number,
  longitude: number,
  radiusKm: number,
  source?: string,
  q?: string,
  limit = 50,
  offset = 0
): string {
  const cell = encodeGeohash(latitude, longitude, 6)
  const rad = Math.round(radiusKm * 10) / 10
  const normQ = (q ?? '').trim().toLowerCase()
  const normSrc = (source ?? '*').trim().toLowerCase()
  return `geo6:${cell}:r${rad}:s=${normSrc}:q=${normQ}:l=${limit}:o=${offset}`
}
