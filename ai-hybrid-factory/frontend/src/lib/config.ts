import { Platform } from 'react-native'

const DEFAULT_API_URL = 'http://localhost:3000'

type GlobalWithRuntimeApi = typeof globalThis & {
  __RS_API_BASE_URL__?: string
  RS_API_BASE_URL?: string
}

/**
 * Resout l'URL de l'API sans jamais exposer de secret dans EXPO_PUBLIC_*.
 * Priorite : injection runtime serve-static.mjs (RS_API_BASE_URL), puis EXPO_PUBLIC_API_URL.
 */
export function resolveApiBaseUrl(
  rawUrl?: string,
  os: string = Platform.OS
): string {
  const g = globalThis as GlobalWithRuntimeApi
  const candidate =
    rawUrl ??
    g.__RS_API_BASE_URL__ ??
    g.RS_API_BASE_URL ??
    process.env.RS_API_BASE_URL ??
    process.env.EXPO_PUBLIC_API_URL ??
    DEFAULT_API_URL

  const base = (candidate.trim() || DEFAULT_API_URL).replace(/\/+$/, '')
  if (os === 'android') {
    return base.replace(/^http:\/\/(localhost|127\.0\.0\.1)(?=[:/]|$)/, 'http://10.0.2.2')
  }
  return base
}

export const API_BASE_URL = resolveApiBaseUrl()
