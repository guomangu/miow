import type { ViewProps } from 'react-native'

export type AgentActionStatus = 'idle' | 'loading' | 'success' | 'error' | 'queued'

export interface AgentEventPayload {
  action: string
  status: AgentActionStatus
  context?: string
  message?: string
  timestamp: string
}

/**
 * Emet un CustomEvent DOM standardise pour que BrowserOS neo ou Playwright
 * intercepte deterministement les resultats asynchrones (Feedback = Logs d'Agent).
 */
export function emitAgentEvent(
  action: string,
  status: AgentActionStatus,
  context?: string,
  message?: string
): AgentEventPayload {
  const detail: AgentEventPayload = {
    action,
    status,
    ...(context ? { context } : {}),
    ...(message ? { message } : {}),
    timestamp: new Date().toISOString(),
  }

  const g = globalThis as {
    dispatchEvent?: (ev: unknown) => boolean
    CustomEvent?: new (type: string, init: { detail: AgentEventPayload }) => unknown
  }
  if (typeof g.dispatchEvent === 'function' && typeof g.CustomEvent === 'function') {
    g.dispatchEvent(new g.CustomEvent('factory:action-status', { detail }))
  }
  return detail
}

/**
 * Genere les attributs DOM Agent-First compatibles Expo Web et React Native strict TS.
 */
export function agentProps(
  action: string,
  context: string,
  busy = false
): Pick<ViewProps, 'testID' | 'aria-busy'> {
  return Object.assign(
    {
      testID: `${action}:${context}`,
      'aria-busy': busy,
    },
    {
      dataSet: {
        agentAction: action,
        agentContext: context,
      },
    }
  )
}
