#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import { AgentRegistry } from '../src/agents/registry.js'
import { config } from '../src/config.js'
import { request, sleep } from '../src/lib/http.js'
import { normalize } from './lib/apiSurface.js'

/**
 * Two independent proofs that no endpoint is invented:
 *
 *   A. STATIC  — declared paths must exist as handlers in the real express
 *                routers (docs/api-surface.json, generated from mars-backend).
 *   B. LIVE    — an unauthenticated GET against the deployed API must not
 *                return 404. 401/403 proves the route exists and is protected;
 *                404 proves it does not exist.
 */

const root = path.resolve(import.meta.dirname, '..')
const args = new Set(process.argv.slice(2))
const staticOnly = args.has('--static-only')
const baseUrl = (process.env.MARS_API_URL || config.apiBaseUrl).replace(/\/+$/, '')
const snapshotFile = path.join(root, 'docs', 'api-surface.json')

const fill = (routePath) => routePath.replace(/:([A-Za-z0-9_]+)/g, '000000000000000000000001')

function loadSurface() {
    if (!fs.existsSync(snapshotFile)) return null
    return JSON.parse(fs.readFileSync(snapshotFile, 'utf8'))
}

async function probe(routePath) {
    const response = await request(`${baseUrl}${fill(routePath)}`, { timeoutMs: 12000 })
    let verdict
    let ok
    if (response.status === 200) { verdict = 'mavjud (ochiq)'; ok = true }
    else if (response.status === 401) { verdict = 'mavjud (himoyalangan)'; ok = true }
    else if (response.status === 403) { verdict = 'mavjud (rol darvozasi)'; ok = true }
    else if (response.status === 400 || response.status === 422) { verdict = 'mavjud (validatsiya)'; ok = true }
    else if (response.status === 404) { verdict = '404 — ENDPOINT YO‘Q'; ok = false }
    else if (response.status === 0) { verdict = `javob yo‘q (${response.error})`; ok = false }
    else { verdict = `mavjud, lekin HTTP ${response.status}`; ok = false }
    return { path: routePath, status: response.status, verdict, ok }
}

async function main() {
    const registry = new AgentRegistry()
    const declared = registry.endpoints()
    const surface = loadSurface()
    const staticSet = surface
        ? new Set(surface.routes.filter((route) => route.method === 'GET').map((route) => normalize(route.path)))
        : null

    console.log(`\nMARS AIOS endpoint auditi — ${new Date().toISOString()}`)
    console.log(`Manba: ${baseUrl}`)
    console.log(`Agentlar: ${registry.all().length} · e'lon qilingan unikal endpoint: ${declared.length}`)

    const unknown = staticSet
        ? declared.filter((endpoint) => !staticSet.has(normalize(endpoint.path)))
        : []
    if (surface) {
        console.log(`\nA) STATIK tekshiruv: backend routerlarida ${staticSet.size} GET route topildi`)
        if (unknown.length) {
            console.log('   Noma’lum endpointlar:')
            for (const endpoint of unknown) console.log(`   ✗ ${endpoint.path}`)
        } else {
            console.log('   ✓ Barcha e’lon qilingan endpointlar routerda mavjud')
        }
    } else {
        console.log('\nA) STATIK tekshiruv o‘tkazib yuborildi (docs/api-surface.json yo‘q)')
    }

    let results = []
    if (!staticOnly) {
        console.log(`\nB) LIVE tekshiruv: har bir endpointga tokensiz GET (404 = yo‘q)`)
        const queue = [...declared]
        const workers = Array.from({ length: 4 }, async () => {
            while (queue.length) {
                const endpoint = queue.shift()
                results.push(await probe(endpoint.path))
                await sleep(25)
            }
        })
        await Promise.all(workers)
        results.sort((a, b) => a.path.localeCompare(b.path))
        const bad = results.filter((result) => !result.ok)
        console.log(`   ✓ ${results.length - bad.length}/${results.length} mavjud`)
        for (const result of bad) console.log(`   ✗ ${result.path} → ${result.verdict}`)
    }

    const byAgent = registry.all().map((agent) => ({
        id: agent.id,
        name: agent.name,
        role: agent.credentialRole,
        endpoints: agent.capabilities.reduce((sum, capability) => sum + capability.endpoints.length, 0),
        capabilities: agent.capabilities.length
    }))

    const lines = []
    lines.push('# MARS AIOS — API endpoint auditi')
    lines.push('')
    lines.push(`- **Sana:** ${new Date().toISOString()}`)
    lines.push(`- **Manba:** \`${baseUrl}\``)
    lines.push(`- **Agentlar:** ${registry.all().length}`)
    lines.push(`- **E’lon qilingan unikal endpoint:** ${declared.length}`)
    lines.push(`- **Statik snapshot:** ${surface ? `${surface.routeCount} route, ${surface.generatedAt}` : 'yo‘q'}`)
    lines.push('')
    lines.push('## Tekshiruv natijasi')
    lines.push('')
    if (surface) {
        lines.push(`- A) Statik: ${unknown.length === 0 ? `✅ barcha ${declared.length} endpoint backend routerlarida mavjud` : `❌ ${unknown.length} endpoint routerda topilmadi`}`)
    }
    if (!staticOnly) {
        const bad = results.filter((result) => !result.ok)
        lines.push(`- B) Live: ${bad.length === 0 ? `✅ ${results.length}/${results.length} endpoint 404 qaytarmadi (401/403 = mavjud va himoyalangan)` : `❌ ${bad.length} endpoint tekshiruvdan o‘tmadi`}`)
    }
    lines.push('')
    lines.push('## Agentlar kesimi')
    lines.push('')
    lines.push('| Agent | MARS roli | Capability | Endpoint |')
    lines.push('| --- | --- | ---: | ---: |')
    for (const row of byAgent) lines.push(`| ${row.name} (\`${row.id}\`) | \`${row.role}\` | ${row.capabilities} | ${row.endpoints} |`)
    lines.push('')
    lines.push('## Endpointlar')
    lines.push('')
    lines.push('| # | Endpoint | Agent(lar) | Live natija |')
    lines.push('| ---: | --- | --- | --- |')
    declared.forEach((endpoint, index) => {
        const live = results.find((result) => result.path === endpoint.path)
        lines.push(`| ${index + 1} | \`${endpoint.path}\` | ${endpoint.agents.join(', ')} | ${live ? `${live.status} — ${live.verdict}` : 'statik' } |`)
    })
    lines.push('')

    const outFile = path.join(root, 'docs', 'API-ENDPOINT-AUDIT.md')
    fs.writeFileSync(outFile, lines.join('\n'))
    console.log(`\nHisobot: ${outFile}`)

    const failed = unknown.length > 0 || results.some((result) => !result.ok)
    process.exitCode = failed ? 1 : 0
}

main().catch((error) => {
    console.error('Audit xatosi:', error.message)
    process.exitCode = 1
})
