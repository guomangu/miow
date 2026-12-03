export interface JobPayload {
  externalId: string
  parentId?: string
}

export interface RateLimit {
  max: number
  durationMs: number
}

export interface BaseAdapter {
  name: string
  rateLimit: RateLimit
  concurrency?: number
  execute(payload: JobPayload): Promise<void>
  executeBatch?(payloads: JobPayload[]): Promise<void>
}

export class AdapterError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly retryable = false
  ) {
    super(message)
    this.name = 'AdapterError'
  }
}

export function requireBaseUrl(envVar: string): string {
  const raw = process.env[envVar]?.trim()
  if (!raw) throw new AdapterError(`${envVar} absent`, 'MISSING_CONFIG')
  try {
    const url = new URL(raw)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') throw new Error('protocol')
    return url.toString().replace(/\/$/, '')
  } catch {
    throw new AdapterError(`${envVar} invalide`, 'INVALID_CONFIG')
  }
}
