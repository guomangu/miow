export interface QueuedMutation {
  id: string
  url: string
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body: unknown
  createdAt: string
  attempts?: number
}

export interface StorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
}

const QUEUE_KEY = 'factory.offline.mutations.v1'
const DEAD_LETTER_KEY = 'factory.offline.deadletter.v1'
const memoryStore = new Map<string, string>()

function resolveStorage(custom?: StorageLike): StorageLike {
  if (custom) return custom
  const ls = (globalThis as { localStorage?: StorageLike }).localStorage
  return ls ?? { getItem: (k) => memoryStore.get(k) ?? null, setItem: (k, v) => { memoryStore.set(k, v) } }
}

function readList(key: string, storage?: StorageLike): QueuedMutation[] {
  const raw = resolveStorage(storage).getItem(key)
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? (parsed as QueuedMutation[]) : []
  } catch {
    return []
  }
}

export const readOfflineQueue = (storage?: StorageLike): QueuedMutation[] => readList(QUEUE_KEY, storage)
export const readDeadLetterQueue = (storage?: StorageLike): QueuedMutation[] => readList(DEAD_LETTER_KEY, storage)

function pushDeadLetter(item: QueuedMutation, storage?: StorageLike): void {
  const store = resolveStorage(storage)
  const dlq = readList(DEAD_LETTER_KEY, store)
  dlq.push(item)
  store.setItem(DEAD_LETTER_KEY, JSON.stringify(dlq.slice(-50)))
}

export function enqueueOfflineAction(
  url: string,
  method: QueuedMutation['method'],
  body: unknown,
  storage?: StorageLike
): QueuedMutation[] {
  const store = resolveStorage(storage)
  const queue = readOfflineQueue(store)
  queue.push({ id: `q-${Date.now()}-${queue.length + 1}`, url, method, body, createdAt: new Date().toISOString(), attempts: 0 })
  store.setItem(QUEUE_KEY, JSON.stringify(queue))
  return queue
}

const isPermanentClientError = (status: number): boolean => status >= 400 && status < 500 && status !== 408 && status !== 429

const DEFAULT_MAX_RETRIES = Math.max(1, Number((globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env?.OFFLINE_QUEUE_MAX_RETRIES || 5))

/** Rejoue la file FIFO en isolant les erreurs 4xx permanentes / retries epuises (anti poison-pill). */
export async function flushOfflineQueue(
  fetchImpl: typeof fetch = fetch,
  storage?: StorageLike,
  maxRetries = DEFAULT_MAX_RETRIES
): Promise<{ flushed: number; remaining: number }> {
  const store = resolveStorage(storage)
  const queue = readOfflineQueue(store)
  if (queue.length === 0) return { flushed: 0, remaining: 0 }

  const remaining: QueuedMutation[] = []
  let flushed = 0
  for (let i = 0; i < queue.length; i += 1) {
    const item = queue[i]
    try {
      const res = await fetchImpl(item.url, { method: item.method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(item.body) })
      if (res.ok) { flushed += 1; continue }
      if (isPermanentClientError(res.status)) { pushDeadLetter(item, store); continue }
    } catch {
      // Erreur reseau transitoire traitee ci-dessous
    }
    const attempts = (item.attempts ?? 0) + 1
    if (attempts >= maxRetries) { pushDeadLetter({ ...item, attempts }, store); continue }
    remaining.push({ ...item, attempts }, ...queue.slice(i + 1))
    break
  }
  store.setItem(QUEUE_KEY, JSON.stringify(remaining))
  return { flushed, remaining: remaining.length }
}
