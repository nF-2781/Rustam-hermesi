#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import { AgentRegistry } from '../src/agents/registry.js'

const root = path.resolve(import.meta.dirname, '..')
const registry = new AgentRegistry()
const lines = []

for (const agent of registry.all()) {
    lines.push('')
    lines.push(`### ${agent.name} (\`${agent.id}\`) — ${agent.title}`)
    lines.push('')
    lines.push(`MARS roli: \`${agent.credentialRole}\` · DID: \`${agent.did}\` · ruxsatlar: ${agent.permissions.map((permission) => `\`${permission}\``).join(', ')}`)
    lines.push('')
    lines.push('| # | Capability | Endpoint | Ruxsat | Maqsad |')
    lines.push('|---:|---|---|---|---|')
    let index = 0
    for (const capability of agent.capabilities) {
        for (const endpoint of capability.endpoints) {
            index += 1
            lines.push(`| ${index} | \`${capability.id}\` | \`GET ${endpoint.path}\` | \`${endpoint.permission}\` | ${endpoint.purpose} |`)
        }
    }
    lines.push('')
    lines.push(`A2A chiqishlari: ${agent.a2a?.calls?.length ? agent.a2a.calls.map((call) => `\`${call}\``).join(', ') : '—'}`)
}

const matrix = ['| Endpoint | Agent(lar) |', '|---|---|']
for (const endpoint of registry.endpoints()) {
    matrix.push(`| \`${endpoint.path}\` | ${endpoint.agents.join(', ')} |`)
}

const output = path.join(root, 'docs', 'agent-endpoint-tables.md')
fs.writeFileSync(output, `<!-- Avtomatik: node scripts/generate-agent-docs.js -->\n${lines.join('\n')}\n`)
const matrixFile = path.join(root, 'docs', 'endpoint-agent-matrix.md')
fs.writeFileSync(matrixFile, `<!-- Avtomatik: node scripts/generate-agent-docs.js -->\n${matrix.join('\n')}\n`)
console.log(`Agent jadvallari: ${output}`)
console.log(`Endpoint matritsasi: ${matrixFile} (${registry.endpoints().length} endpoint)`)
