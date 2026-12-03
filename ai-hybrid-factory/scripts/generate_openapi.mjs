#!/usr/bin/env node
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const SPEC_TS = path.join(ROOT_DIR, 'backend', 'src', 'lib', 'openapi.ts')
const SPEC_DIST = path.join(ROOT_DIR, 'backend', 'dist', 'lib', 'openapi.js')
const OUT_FILE = path.join(ROOT_DIR, 'docs', 'openapi.json')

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
      const res = spawnSync(process.execPath, ['--experimental-strip-types', fileURLToPath(import.meta.url)], {
        stdio: 'inherit',
      })
      process.exit(res.status ?? 1)
    }
    throw err
  }
}

const spec = await loadSpec()
fs.mkdirSync(path.dirname(OUT_FILE), { recursive: true })
const next = JSON.stringify(spec, null, 2) + '\n'
const prev = fs.existsSync(OUT_FILE) ? fs.readFileSync(OUT_FILE, 'utf-8') : ''
if (prev !== next) {
  fs.writeFileSync(OUT_FILE, next, 'utf-8')
  console.log(`[openapi] Mis a jour : ${OUT_FILE}`)
} else {
  console.log(`[openapi] A jour : ${OUT_FILE}`)
}
