# infra/

Dockerfiles qualifies (`docker.io/...`) utilises exclusivement par `compose.yaml` sur Fedora 44 (Podman 5+ rootless, SELinux `:z`).

- `backend.Dockerfile` : API Hono TypeScript (`:3000`)
- `harvester.Dockerfile` : Worker BullMQ + montage lecture seule `/app/shared-db` (`:3001`)
- `frontend.Dockerfile` : Serveur statique Expo Web + injection dynamique `RS_API_BASE_URL` (`:8081`)

> Sur Vast.ai GPU, ces Dockerfiles ne sont jamais executes (pas de Podman-in-Docker) ; les services PostgreSQL/PostGIS et Redis tournent nativement.
