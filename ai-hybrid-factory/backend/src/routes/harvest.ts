import { Hono } from 'hono'
import { z } from 'zod'
import { ApiError } from '../lib/errors.js'
import { enqueueHarvestBatch, enqueueHarvestJob } from '../lib/queue.js'

const AdapterParamSchema = z
  .string()
  .trim()
  .regex(/^[a-z0-9][a-z0-9-]{0,63}$/, "Nom d'adaptateur invalide.")

const PayloadSchema = z.object({
  externalId: z.string().trim().min(1).max(256),
  parentId: z.string().trim().min(1).max(256).optional(),
})

const BatchPayloadSchema = z.object({
  items: z.array(PayloadSchema).min(1).max(50),
})

export interface HarvestDeps {
  enqueue: typeof enqueueHarvestJob
  enqueueBatch?: typeof enqueueHarvestBatch
}

async function parseJsonBody(c: { req: { json: () => Promise<unknown> } }): Promise<unknown> {
  try {
    return await c.req.json()
  } catch {
    throw new ApiError(400, 'INVALID_JSON', 'Corps JSON invalide ou manquant.')
  }
}

export function createHarvestRouter(
  deps: HarvestDeps = { enqueue: enqueueHarvestJob, enqueueBatch: enqueueHarvestBatch }
): Hono {
  const router = new Hono()

  router.post('/api/harvest/:adapter', async (c) => {
    const adapter = AdapterParamSchema.parse(c.req.param('adapter'))
    const payload = PayloadSchema.parse(await parseJsonBody(c))
    const job = await deps.enqueue(adapter, payload)
    return c.json({ status: 'accepted', ...job, payload }, 202)
  })

  router.post('/api/harvest/:adapter/batch', async (c) => {
    const adapter = AdapterParamSchema.parse(c.req.param('adapter'))
    const { items } = BatchPayloadSchema.parse(await parseJsonBody(c))
    if (deps.enqueueBatch) {
      const batch = await deps.enqueueBatch(adapter, items)
      return c.json({ status: 'accepted', count: items.length, ...batch }, 202)
    }
    const jobs = await Promise.all(
      items.map(async (item) => {
        const res = await deps.enqueue(adapter, item)
        return { externalId: item.externalId, jobId: res.jobId }
      })
    )
    return c.json({ status: 'accepted', count: items.length, queue: `harvest-${adapter}`, jobs }, 202)
  })

  return router
}
