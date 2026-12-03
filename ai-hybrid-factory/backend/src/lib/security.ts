import { createHash, randomUUID, timingSafeEqual } from 'node:crypto'

const SAFE_REQ_ID_RE = /^[A-Za-z0-9._-]{8,64}$/

export function resolveRequestId(incoming?: string): string {
  const trimmed = incoming?.trim()
  return trimmed && SAFE_REQ_ID_RE.test(trimmed) ? trimmed : randomUUID()
}

export function verifyBearerToken(authHeader: string | undefined, expectedSecret: string | undefined): boolean {
  const secret = expectedSecret?.trim()
  if (!secret || !authHeader) return false
  const match = authHeader.match(/^Bearer\s+(.+)$/i)
  if (!match) return false
  const provided = match[1].trim()
  if (!provided) return false
  const a = createHash('sha256').update(provided).digest()
  const b = createHash('sha256').update(secret).digest()
  return timingSafeEqual(a, b)
}

export function isAuthEnforced(
  env: { authRequired?: string; nodeEnv?: string; secret?: string } = {
    authRequired: process.env.AUTH_REQUIRED,
    nodeEnv: process.env.NODE_ENV,
    secret: process.env.AUTH_SECRET,
  }
): boolean {
  const hasSecret = Boolean(env.secret?.trim())
  if (!hasSecret) return false
  return env.authRequired === 'true' || env.nodeEnv === 'production'
}

export interface RateLimitDecision {
  allowed: boolean
  remaining: number
  retryAfterSec: number
}

/** Limiteur glissant en memoire sans dependance externe pour les routes de mutation. */
export class SlidingWindowLimiter {
  private readonly hits = new Map<string, number[]>()
  readonly maxRequests: number
  readonly windowMs: number

  constructor(maxRequests = 60, windowMs = 60_000) {
    this.maxRequests = maxRequests
    this.windowMs = windowMs
  }

  allow(key: string, now = Date.now()): RateLimitDecision {
    const cutoff = now - this.windowMs
    const prev = (this.hits.get(key) ?? []).filter((ts) => ts > cutoff)
    if (prev.length >= this.maxRequests) {
      this.hits.set(key, prev)
      const oldest = prev[0] ?? now
      const retryAfterSec = Math.max(1, Math.ceil((oldest + this.windowMs - now) / 1000))
      return { allowed: false, remaining: 0, retryAfterSec }
    }
    prev.push(now)
    this.hits.set(key, prev)
    if (this.hits.size > 1_000) this.prune(cutoff)
    return { allowed: true, remaining: Math.max(0, this.maxRequests - prev.length), retryAfterSec: 0 }
  }

  private prune(cutoff: number): void {
    for (const [k, stamps] of this.hits.entries()) {
      const alive = stamps.filter((ts) => ts > cutoff)
      if (alive.length === 0) this.hits.delete(k)
      else this.hits.set(k, alive)
    }
  }
}
