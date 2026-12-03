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
      if (longitude >= mid) { ch = (ch << 1) | 1; lngRange[0] = mid } else { ch <<= 1; lngRange[1] = mid }
    } else {
      const mid = (latRange[0] + latRange[1]) / 2
      if (latitude >= mid) { ch = (ch << 1) | 1; latRange[0] = mid } else { ch <<= 1; latRange[1] = mid }
    }
    isEven = !isEven
    if (++bit === 5) { hash += BASE32[ch]; bit = 0; ch = 0 }
  }
  return hash
}

/** Decode la boite englobante WGS 84 d'une cellule GeoHash. */
export function decodeGeohashBounds(geohash: string): GeoBounds {
  let latRange: [number, number] = [-90, 90]
  let lngRange: [number, number] = [-180, 180]
  let isEven = true
  for (const c of geohash.toLowerCase()) {
    const idx = BASE32.indexOf(c)
    if (idx === -1) throw new RangeError(`GeoHash invalide : ${geohash}`)
    for (let mask = 16; mask >= 1; mask >>= 1) {
      if (isEven) {
        const mid = (lngRange[0] + lngRange[1]) / 2
        if (idx & mask) lngRange[0] = mid; else lngRange[1] = mid
      } else {
        const mid = (latRange[0] + latRange[1]) / 2
        if (idx & mask) latRange[0] = mid; else latRange[1] = mid
      }
      isEven = !isEven
    }
  }
  return { minLat: latRange[0], maxLat: latRange[1], minLng: lngRange[0], maxLng: lngRange[1] }
}

/** Retourne la cellule GeoHash-6 centrale et ses 8 voisines pour invalidation frontaliere. */
export function geohashNeighbors(latitude: number, longitude: number, precision = 6): string[] {
  const center = encodeGeohash(latitude, longitude, precision)
  const b = decodeGeohashBounds(center)
  const dLat = (b.maxLat - b.minLat) * 0.9
  const dLng = (b.maxLng - b.minLng) * 0.9
  const cells = new Set<string>([center])
  for (const latOff of [-dLat, 0, dLat]) {
    for (const lngOff of [-dLng, 0, dLng]) {
      const lat = Math.max(-90, Math.min(90, latitude + latOff))
      const lng = ((longitude + lngOff + 540) % 360) - 180
      cells.add(encodeGeohash(lat, lng, precision))
    }
  }
  return [...cells]
}

/** Construit la cle deterministe de cache spatial (GeoHash-6 + rayon + filtres). */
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
