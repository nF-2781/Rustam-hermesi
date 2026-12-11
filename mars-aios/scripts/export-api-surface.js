#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import { extractSurface } from './lib/apiSurface.js'

const root = path.resolve(import.meta.dirname, '..')
const backend = process.env.MARS_BACKEND_DIR || path.resolve(root, '..', 'mars-backend')
const routerDir = path.join(backend, 'src', 'router')

if (!fs.existsSync(routerDir)) {
    console.error(`Router papkasi topilmadi: ${routerDir}`)
    console.error('MARS_BACKEND_DIR ni ko‘rsating yoki docs/api-surface.json snapshotidan foydalaning.')
    process.exit(1)
}

const surface = extractSurface(routerDir)
const output = path.join(root, 'docs', 'api-surface.json')
fs.mkdirSync(path.dirname(output), { recursive: true })
fs.writeFileSync(output, JSON.stringify(surface, null, 2))
console.log(`${surface.routeCount} route (mount aliaslari bilan) → ${output}`)
