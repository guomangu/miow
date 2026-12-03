import type { ConnectionOptions } from 'bullmq'

export function redisConnection(): ConnectionOptions {
  const url = new URL(process.env.REDIS_URL ?? 'redis://127.0.0.1:6379')
  const database = url.pathname.replace('/', '')
  return {
    host: url.hostname,
    port: Number(url.port || 6379),
    ...(url.username ? { username: decodeURIComponent(url.username) } : {}),
    ...(url.password ? { password: decodeURIComponent(url.password) } : {}),
    ...(database ? { db: Number(database) } : {}),
    ...(url.protocol === 'rediss:' ? { tls: {} } : {}),
  }
}

export function redisLabel(): string {
  try {
    const url = new URL(process.env.REDIS_URL ?? 'redis://127.0.0.1:6379')
    return `${url.hostname}:${url.port || 6379}`
  } catch {
    return 'redis'
  }
}
