import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { closeDb, getSql } from './client.js'

const MIGRATION_LOCK_KEY = 748_291_01

function migrationsDir(): string {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  return path.join(currentDir, 'migrations')
}

export async function runMigrations(): Promise<string[]> {
  const dir = migrationsDir()
  const entries = (await readdir(dir)).filter((name) => name.endsWith('.sql')).sort()
  if (entries.length === 0) return []

  const appliedNow: string[] = []
  await getSql().begin(async (tx) => {
    await tx`SELECT pg_advisory_xact_lock(${MIGRATION_LOCK_KEY})`
    await tx`
      CREATE TABLE IF NOT EXISTS schema_migrations (
        id text PRIMARY KEY,
        applied_at timestamptz NOT NULL DEFAULT now()
      )
    `
    const existing = await tx<{ id: string }[]>`SELECT id FROM schema_migrations`
    const known = new Set(existing.map((row) => row.id))

    for (const file of entries) {
      if (known.has(file)) continue
      const ddl = await readFile(path.join(dir, file), 'utf8')
      await tx.unsafe(ddl)
      await tx`INSERT INTO schema_migrations (id) VALUES (${file}) ON CONFLICT DO NOTHING`
      appliedNow.push(file)
    }
  })

  return appliedNow
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  runMigrations()
    .then(async (applied) => {
      console.log(`[db:migrate] Migrations appliquees : ${applied.join(', ') || 'aucune'}`)
      await closeDb()
    })
    .catch(async (err) => {
      console.error('[db:migrate] Erreur :', err)
      await closeDb()
      process.exit(1)
    })
}
