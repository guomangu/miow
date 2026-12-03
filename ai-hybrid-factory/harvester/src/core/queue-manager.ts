import { createHash } from 'node:crypto'
import { Queue, UnrecoverableError, Worker, type Job, type JobsOptions } from 'bullmq'
import { ZodError } from 'zod'
import { redisConnection } from '../config/redis.js'
import { AdapterError, type BaseAdapter, type JobPayload } from './base-adapter.js'
import { HttpError } from './http-client.js'

const DEDUPE_WINDOW_MS = Math.max(1_000, Number(process.env.HARVEST_DEDUPE_WINDOW_MS || 60_000))
const queues = new Map<string, Queue<JobPayload | JobPayload[]>>()

export function queueName(adapterName: string): string {
  return `harvest-${adapterName.replace(/[^a-zA-Z0-9_-]/g, '-')}`
}

export function jobId(adapterName: string, payload: JobPayload, now = Date.now()): string {
  const bucket = Math.floor(now / DEDUPE_WINDOW_MS)
  const key = JSON.stringify([adapterName, payload.parentId ?? null, payload.externalId, bucket])
  return createHash('sha1').update(key).digest('hex')
}

export function getQueue(adapterName: string): Queue<JobPayload | JobPayload[]> {
  let queue = queues.get(adapterName)
  if (!queue) {
    queue = new Queue<JobPayload | JobPayload[]>(queueName(adapterName), {
      connection: redisConnection(),
      defaultJobOptions: {
        attempts: 5,
        backoff: { type: 'exponential', delay: 2_000 },
        removeOnComplete: { count: 1_000 },
        removeOnFail: { count: 5_000 },
      },
    })
    queue.on('error', (error) => console.error(`[harvester:${adapterName}]`, error.message))
    queues.set(adapterName, queue)
  }
  return queue
}

export async function dispatchNextJob(
  adapterName: string,
  payload: JobPayload,
  options: JobsOptions = {}
): Promise<void> {
  await getQueue(adapterName).add('harvest', payload, { jobId: jobId(adapterName, payload), ...options })
}

export function startWorker(adapter: BaseAdapter): Worker<JobPayload | JobPayload[]> {
  const worker = new Worker<JobPayload | JobPayload[]>(
    queueName(adapter.name),
    async (job: Job<JobPayload | JobPayload[]>) => {
      try {
        if (Array.isArray(job.data)) {
          if (adapter.executeBatch) await adapter.executeBatch(job.data)
          else for (const item of job.data) await adapter.execute(item)
        } else {
          await adapter.execute(job.data)
        }
      } catch (error) {
        if (error instanceof HttpError && error.status === 429) {
          const ms = Math.max(error.retryAfterMs ?? 60_000, 1_000)
          await getQueue(adapter.name).rateLimit(ms)
          throw Worker.RateLimitError()
        }
        if (error instanceof ZodError || (error instanceof AdapterError && !error.retryable)) {
          throw new UnrecoverableError(error.message)
        }
        throw error
      }
    },
    {
      connection: redisConnection(),
      concurrency: adapter.concurrency ?? 1,
      limiter: { max: adapter.rateLimit.max, duration: adapter.rateLimit.durationMs },
    }
  )
  worker.on('failed', (job, error) => console.error(`[harvester:${adapter.name}] ${job?.id ?? '?'} : ${error.message}`))
  worker.on('error', (error) => console.error(`[harvester:${adapter.name}]`, error.message))
  return worker
}

export async function checkRedisHealth(timeoutMs = 1_500): Promise<boolean> {
  try {
    const info = await Promise.race([
      getQueue('healthcheck').client.then((client) => client.info()),
      new Promise<string>((_, reject) => setTimeout(() => reject(new Error('Redis timeout')), timeoutMs)),
    ])
    return info.includes('redis_version') || info.length > 0
  } catch {
    return false
  }
}

export async function closeQueues(): Promise<void> {
  await Promise.all([...queues.values()].map((queue) => queue.close()))
  queues.clear()
}
