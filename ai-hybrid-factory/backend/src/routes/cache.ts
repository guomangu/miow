import { Hono } from 'hono'
import { getCacheStats, purgeExpiredCache } from '../db/spatial-cache.js'

export interface CacheDeps {
  getCacheStats: typeof getCacheStats
  purgeExpiredCache: typeof purgeExpiredCache
}

const defaultDeps: CacheDeps = { getCacheStats, purgeExpiredCache }

export function createCacheRouter(deps: CacheDeps = defaultDeps): Hono {
  const router = new Hono()

  router.get('/api/cache/stats', async (c) => {
    const stats = await deps.getCacheStats()
    return c.json(stats)
  })

  router.post('/api/cache/purge', async (c) => {
    const purged = await deps.purgeExpiredCache()
    return c.json({ purged })
  })

  return router
}
