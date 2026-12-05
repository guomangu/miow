#!/usr/bin/env node
/**
 * Lint contractuel leger (sans dependance) : modularite, secrets, primitives dangereuses.
 * Usage : npm run lint
 */
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'

const ROOT = resolve(process.cwd())
const APP_DIRS = ['backend/src', 'harvester/src', 'frontend/src', 'packages']
const MAX_LINES = Number(process.env.GPU_MAX_FILE_LINES || 100)
const SOURCE_EXT = new Set(['.ts', '.tsx', '.js', '.mjs', '.py', '.sh'])
const SECRET_RE = /(?:sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})/
const EXPO_SECRET_RE = /EXPO_PUBLIC_[A-Z0-9_]*(?:SECRET|TOKEN|KEY|PASSWORD)/i
const DANGEROUS_RE = /\beval\s*\(|\bnew\s+Function\s*\(|\bsql\.raw\s*\(/
const SHELL_DANGER_RE = /\|\s*head\b|\brm\s+-rf\s+\/|sed\s+-i(?:\s|$)/

const errors = []

function walk(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (['node_modules', 'dist', '.expo', '__pycache__', '.git'].includes(entry.name)) continue
    const full = join(dir, entry.name)
    if (entry.isDirectory()) walk(full)
    else if (entry.isFile() && SOURCE_EXT.has(entry.name.slice(entry.name.lastIndexOf('.')))) checkFile(full)
  }
}

function checkFile(file) {
  const rel = relative(ROOT, file)
  const text = readFileSync(file, 'utf8')
  const lines = text.split('\n').length - (text.endsWith('\n') ? 1 : 0)
  if (lines > MAX_LINES) errors.push(`${rel}: ${lines} lignes > ${MAX_LINES}`)
  if (SECRET_RE.test(text)) errors.push(`${rel}: secret en dur detecte`)
  if (rel.startsWith('frontend/src') && EXPO_SECRET_RE.test(text)) {
    errors.push(`${rel}: variable sensible EXPO_PUBLIC_* interdite`)
  }
  if (DANGEROUS_RE.test(text)) errors.push(`${rel}: primitive dangereuse (eval/new Function/sql.raw)`)
  if (file.endsWith('.sh') && SHELL_DANGER_RE.test(text)) errors.push(`${rel}: construction shell dangereuse`)
}

for (const dir of APP_DIRS) {
  const full = join(ROOT, dir)
  try {
    if (statSync(full).isDirectory()) walk(full)
  } catch {
    continue
  }
}

if (errors.length) {
  console.error(`[lint] ${errors.length} violation(s) contractuelle(s):`)
  for (const err of errors) console.error(` - ${err}`)
  process.exit(1)
}
console.log(`[lint] OK (${APP_DIRS.join(', ')} ; <= ${MAX_LINES} lignes)`)
