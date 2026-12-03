export interface QueuedMutation {
  id: string
  url: string
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body: unknown
  createdAt: string
}

export interface StorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
}

const QUEUE_KEY = 'factory.offline.mutations.v1'
const memoryStore = new Map<string, string>()

function resolveStorage(custom?: StorageLike): StorageLike {
  if (custom) return custom
  const ls = (globalThis as { localStorage?: StorageLike }).localStorage
  if (ls) return ls
  return {
    getItem: (k) => memoryStore.get(k) ?? null,
    setItem: (k, v) => {
      memoryStore.set(k, v)
    },
  }
}

export function readOfflineQueue(storage?: StorageLike): QueuedMutation[] {
  const raw = resolveStorage(storage).getItem(QUEUE_KEY)
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? (parsed as QueuedMutation[]) : []
  } catch {
    return []
  }
}

export function enqueueOfflineAction(
  url: string,
  method: QueuedMutation['method'],
  body: unknown,
  storage?: StorageLike
): QueuedMutation[] {
  const store = resolveStorage(storage)
  const queue = readOfflineQueue(store)
  queue.push({
    id: `q-${Date.now()}-${queue.length + 1}`,
    url,
    method,
    body,
    createdAt: new Date().toISOString(),
  })
  store.setItem(QUEUE_KEY, JSON.stringify(queue))
  return queue
}

export async function flushOfflineQueue(
  fetchImpl: typeof fetch = fetch,
  storage?: StorageLike
): Promise<{ flushed: number; remaining: number }> {
  const store = resolveStorage(storage)
  const queue = readOfflineQueue(store)
  if (queue.length === 0) return { flushed: 0, remaining: 0 }

  const remaining: QueuedMutation[] = []
  let flushed = 0
  for (let i = 0; i < queue.length; i += 1) {
    const item = queue[i]
    try {
      const res = await fetchImpl(item.url, {
        method: item.method,
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(item.body),
      })
      if (!res.ok) {
        remaining.push(...queue.slice(i))
        break
      }
      flushed += 1
    } catch {
      remaining.push(...queue.slice(i))
      break
    }
  }
  store.setItem(QUEUE_KEY, JSON.stringify(remaining))
  return { flushed, remaining: remaining.length }
}
