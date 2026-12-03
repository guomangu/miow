#!/usr/bin/env node
/**
 * Reinitialise proprement les compteurs/journaux d'etat de la factory (sans toucher au code source).
 * Usage : node scripts/reset_project.mjs [--dry-run] [--yes]
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const args = new Set(process.argv.slice(2))
const dryRun = args.has('--dry-run')
const confirmed = args.has('--yes') || dryRun

if (!confirmed) {
  console.error('[reset] Ajouter --dry-run pour previsualiser ou --yes pour effacer les etats runtime.')
  process.exit(2)
}

const stateFiles = [
  '.CYCLE_COUNT',
  '.DONE',
  '.BUDGET_SPENT_USD',
  '.STAGNATION_COUNT',
  '.LAST_ERROR_HASH',
  '.ACTIVE_INSTANCE_ID',
  'logs/gpu_memory.json',
  'logs/gpu_cycle_summary.json',
  'logs/qa_feedback.md',
  'logs/gpu_dev_loop.log',
]

let count = 0
for (const rel of stateFiles) {
  const target = path.join(ROOT_DIR, rel)
  if (fs.existsSync(target)) {
    count += 1
    if (dryRun) {
      console.log(`[reset:dry-run] Supprimerait ${rel}`)
    } else {
      fs.unlinkSync(target)
      console.log(`[reset] Supprime : ${rel}`)
    }
  }
}

if (count === 0) {
  console.log('[reset] Etat de la factory deja vierge.')
}
