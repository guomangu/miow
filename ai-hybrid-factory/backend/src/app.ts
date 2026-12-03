import { Hono, type Context, type Next } from 'hono'
import { cors } from 'hono/cors'
import { secureHeaders } from 'hono/secure-headers'
import { checkDatabaseHealth } from './db/client.js'
import { parseCorsOrigins } from './lib/env.js'
import { registerErrorHandlers } from './lib/errors.js'
import { buildOpenApiSpec } from './lib/openapi.js'
import { checkRedisHealth } from './lib/queue.js'
import { isAuthEnforced, resolveRequestId, SlidingWindowLimiter, verifyBearerToken } from './lib/security.js'
import { createCacheRouter, type CacheDeps } from './routes/cache.js'
import { createHarvestRouter, type HarvestDeps } from './routes/harvest.js'
import { createHealthRouter, type HealthDeps } from './routes/health.js'
import { createLocationsRouter, type LocationsDeps } from './routes/locations.js'

export interface AppDeps {
  health?: HealthDeps
  locations?: LocationsDeps
  harvest?: HarvestDeps
  cache?: CacheDeps
  corsOrigins?: string[]
  authSecret?: string
  authRequired?: boolean
  rateLimitMax?: number
}

export function createApp(deps: AppDeps = {}): Hono {
  const app = new Hono()
  const allowedOrigins = deps.corsOrigins ?? parseCorsOrigins(process.env.CORS_ORIGINS)
  const secret = deps.authSecret ?? process.env.AUTH_SECRET
  const enforceAuth = isAuthEnforced({
    authRequired: deps.authRequired ? 'true' : process.env.AUTH_REQUIRED,
    nodeEnv: process.env.NODE_ENV,
    secret,
  })
  const limiter = new SlidingWindowLimiter(
    deps.rateLimitMax ?? Number(process.env.RATE_LIMIT_MAX || 120),
    Math.max(1_000, Number(process.env.RATE_LIMIT_WINDOW_MS || 60_000))
  )

  app.use('*', async (c, next) => {
    const reqId = resolveRequestId(c.req.header('x-request-id'))
    c.header('X-Request-Id', reqId)
    await next()
  })
  app.use('*', secureHeaders())
  app.use(
    '*',
    cors({
      origin: (origin) => (allowedOrigins.includes('*') || allowedOrigins.includes(origin) ? origin : null),
      allowMethods: ['GET', 'POST', 'OPTIONS'],
      allowHeaders: ['Content-Type', 'Authorization', 'X-Request-Id'],
    })
  )

  const guardMutation = async (c: Context, next: Next) => {
    if (c.req.method === 'POST') {
      const clientKey = c.req.header('x-forwarded-for')?.split(',')[0]?.trim() || 'local'
      const rl = limiter.allow(clientKey)
      if (!rl.allowed) {
        c.header('Retry-After', String(rl.retryAfterSec))
        return c.json({ error: { code: 'RATE_LIMITED', message: 'Trop de requetes sur la file asynchrone.' } }, 429)
      }
      if (enforceAuth && !verifyBearerToken(c.req.header('authorization'), secret)) {
        return c.json({ error: { code: 'UNAUTHORIZED', message: 'Jeton Bearer invalide ou manquant.' } }, 401)
      }
    }
    await next()
  }

  app.use('/api/harvest/*', guardMutation)
  app.use('/api/cache/purge', guardMutation)

  app.get('/', (c) =>
    c.json({ name: 'universal-stack-api', status: 'running', health: '/health', openapi: '/openapi.json', locations: '/api/locations' })
  )
  app.get('/openapi.json', (c) => c.json(buildOpenApiSpec()))
  app.route('/', createHealthRouter(deps.health ?? { checkDb: checkDatabaseHealth, checkRedis: checkRedisHealth }))
  app.route('/', createLocationsRouter(deps.locations))
  app.route('/', createHarvestRouter(deps.harvest))
  app.route('/', createCacheRouter(deps.cache))

  registerErrorHandlers(app)
  return app
}
