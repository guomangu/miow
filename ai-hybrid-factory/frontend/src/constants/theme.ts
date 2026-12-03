/**
 * Design tokens lumineux & contrastes (inspires d'Aero) pour une UI lisible et coherente.
 */
export const Theme = {
  colors: {
    canvas: '#F2F7FC',
    surface: 'rgba(255, 255, 255, 0.92)',
    surfaceBorder: '#D5E3F2',
    textPrimary: '#0F172A',
    textSecondary: '#475569',
    accent: '#0284C7',
    accentText: '#FFFFFF',
    successBg: '#ECFDF5',
    successText: '#065F46',
    errorBg: '#FEF2F2',
    errorText: '#991B1B',
    infoBg: '#EFF6FF',
    infoText: '#1E40AF',
  },
  radius: {
    sm: 12,
    md: 18,
    lg: 24,
    pill: 999,
  },
  spacing: {
    xs: 6,
    sm: 12,
    md: 18,
    lg: 24,
  },
} as const
