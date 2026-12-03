#!/usr/bin/env node
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const SPEC_TS = path.join(ROOT_DIR, 'backend', 'src', 'lib', 'openapi.ts')
const SPEC_DIST = path.join(ROOT_DIR, 'backend', 'dist', 'lib', 'openapi.js')
const ROUTES_DIR = path.join(ROOT_DIR, 'backend', 'src', 'routes')
const OUT_FILE = path.join(ROOT_DIR, 'docs', 'openapi.json')
const CHECK_ONLY = process.argv.includes('--check')

function extractDeclaredRoutes(routesDir) {
  if (!fs.existsSync(routesDir)) return []
  const found = new Set()
  const re = /\b(?:app|router)\.(?:get|post|put|patch|delete)\(\s*['"]([^'"]+)['"]/g
  for (const name of fs.readdirSync(routesDir).sort()) {
    if (!name.endsWith('.ts')) continue
    const text = fs.readFileSync(path.join(routesDir, name), 'utf-8')
    for (const match of text.matchAll(re)) {
      found.add(match[1].replace(/:([A-Za-z_][A-Za-z0-9_]*)/g, '{$1}'))
    }
  }
  return [...found].sort()
}

async function loadSpec() {
  if (fs.existsSync(SPEC_DIST)) {
    const mod = await import(pathToFileURL(SPEC_DIST).href)
    return mod.buildOpenApiSpec()
  }
  try {
    const mod = await import(pathToFileURL(SPEC_TS).href)
    return mod.buildOpenApiSpec()
  } catch (err) {
    if (!process.execArgv.includes('--experimental-strip-types')) {
      const res = spawnSync(
        process.execPath,
        ['--experimental-strip-types', fileURLToPath(import.meta.url), ...process.argv.slice(2)],
        { stdio: 'inherit' }
      )
      process.exit(res.status ?? 1)
    }
    throw err
  }
}

const spec = await loadSpec()
const specPaths = new Set(Object.keys(spec.paths || {}))
const declaredRoutes = extractDeclaredRoutes(ROUTES_DIR)
const missingRoutes = declaredRoutes.filter((r) => !specPaths.has(r))
if (missingRoutes.length > 0) {
  console.error(`[openapi] Routes absentes de openapi.ts : ${missingRoutes.join(', ')}`)
  process.exit(1)
}

const next = JSON.stringify(spec, null, 2) + '\n'
const prev = fs.existsSync(OUT_FILE) ? fs.readFileSync(OUT_FILE, 'utf-8') : ''
if (CHECK_ONLY) {
  if (prev !== next) {
    console.error(`[openapi] Desynchronisation detectee : relancer 'node scripts/generate_openapi.mjs'`)
    process.exit(1)
  }
  console.log(`[openapi] Parite routes <-> openapi.ts <-> docs/openapi.json OK (${declaredRoutes.length} routes)`)
  process.exit(0)
}

fs.mkdirSync(path.dirname(OUT_FILE), { recursive: true })
if (prev !== next) {
  fs.writeFileSync(OUT_FILE, next, 'utf-8')
  console.log(`[openapi] Mis a jour : ${OUT_FILE}`)
} else {
  console.log(`[openapi] A jour : ${OUT_FILE}`)
}
