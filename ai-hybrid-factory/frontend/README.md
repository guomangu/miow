# Frontend (`Expo ~57 + React 19.2 + Expo Router`)

Application client universelle (Web statique via `scripts/serve-static.mjs` + Mobile) conçue selon les principes **Agent-First** et **Offline-First**.

## Fichiers Clés

- `src/app/index.tsx` & `src/app/_layout.tsx` : Écrans Expo Router.
- `src/constants/theme.ts` : Palette lumineuse contrastée, espacements et rayons.
- `src/components/AtomicActionCard.tsx` : Micro-formulaire atomique avec spinner, toast visible et marqueurs agent.
- `src/lib/agent-events.ts` : Attributs `agentProps()` (`data-agent-action`, `data-agent-context`, `aria-busy`) et `CustomEvent` `factory:action-status`.
- `src/lib/offline-queue.ts` : File de mutations locale hors-ligne (`enqueueOfflineAction` / `flushOfflineQueue`).
- `src/lib/config.ts` : Résolution runtime `RS_API_BASE_URL` (aucun secret dans `EXPO_PUBLIC_*`).

## Vérification

- `npm run typecheck -w frontend` et `npm run build -w frontend`.
