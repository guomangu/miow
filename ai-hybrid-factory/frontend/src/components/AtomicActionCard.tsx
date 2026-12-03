import type { ReactNode } from 'react'
import { ActivityIndicator, Pressable, Text, View } from 'react-native'
import { Theme } from '../constants/theme'
import { agentProps, type AgentActionStatus } from '../lib/agent-events'

export interface AtomicActionCardProps {
  title: string
  subtitle: string
  actionName: string
  contextId: string
  buttonLabel: string
  status: AgentActionStatus
  feedbackText?: string
  onSubmit: () => void
  children?: ReactNode
}

const STATUS_STYLE: Record<AgentActionStatus, { bg: string; fg: string }> = {
  idle: { bg: Theme.colors.infoBg, fg: Theme.colors.infoText },
  loading: { bg: Theme.colors.infoBg, fg: Theme.colors.infoText },
  success: { bg: Theme.colors.successBg, fg: Theme.colors.successText },
  queued: { bg: Theme.colors.infoBg, fg: Theme.colors.infoText },
  error: { bg: Theme.colors.errorBg, fg: Theme.colors.errorText },
}

export function AtomicActionCard({
  title,
  subtitle,
  actionName,
  contextId,
  buttonLabel,
  status,
  feedbackText,
  onSubmit,
  children,
}: AtomicActionCardProps) {
  const busy = status === 'loading'
  const badge = STATUS_STYLE[status]

  return (
    <View
      style={{
        backgroundColor: Theme.colors.surface,
        borderColor: Theme.colors.surfaceBorder,
        borderWidth: 1,
        borderRadius: Theme.radius.lg,
        padding: Theme.spacing.md,
        gap: Theme.spacing.sm,
      }}
    >
      <Text style={{ fontSize: 18, fontWeight: '700', color: Theme.colors.textPrimary }}>{title}</Text>
      <Text style={{ fontSize: 14, color: Theme.colors.textSecondary }}>{subtitle}</Text>
      {children}
      <Pressable
        onPress={onSubmit}
        disabled={busy}
        {...agentProps(actionName, contextId, busy)}
        style={{
          backgroundColor: Theme.colors.accent,
          borderRadius: Theme.radius.pill,
          paddingVertical: 12,
          paddingHorizontal: 18,
          flexDirection: 'row',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 8,
          opacity: busy ? 0.7 : 1,
        }}
      >
        {busy ? <ActivityIndicator size="small" color={Theme.colors.accentText} /> : null}
        <Text style={{ color: Theme.colors.accentText, fontWeight: '600', fontSize: 15 }}>{buttonLabel}</Text>
      </Pressable>
      {feedbackText ? (
        <View style={{ backgroundColor: badge.bg, borderRadius: Theme.radius.sm, padding: 10 }}>
          <Text style={{ color: badge.fg, fontSize: 13 }}>{feedbackText}</Text>
        </View>
      ) : null}
    </View>
  )
}
