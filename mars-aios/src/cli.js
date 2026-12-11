#!/usr/bin/env node
import { spawnSync } from 'node:child_process'
import { config } from './config.js'
import { createSystem } from './kernel/system.js'
import { resolveHuman, sandboxHuman } from './identity/humans.js'
import { evaluateAbac } from './policy/abac.js'
import { permissionsForRole } from './policy/rbac.js'

const [command, ...rest] = process.argv.slice(2)
const flags = {}
const positional = []
for (const item of rest) {
    if (item.startsWith('--')) {
        const [key, ...value] = item.slice(2).split('=')
        flags[key] = value.length ? value.join('=') : true
    } else {
        positional.push(item)
    }
}


function table(headers, rows) {
    const widths = headers.map((header, index) =>
        Math.max(String(header).length, ...rows.map((row) => String(row[index] ?? '').length)))
    const line = (cells) => cells.map((cell, index) => String(cell ?? '').padEnd(widths[index])).join('  ')
    console.log(line(headers))
    console.log(widths.map((width) => '-'.repeat(width)).join('  '))
    for (const row of rows) console.log(line(row))
}

function printCitations(citations) {
    if (citations.length === 0) {
        console.log('  (manba yo‘q)')
        return
    }
    table(
        ['HTTP', 'Endpoint', 'Query', 'Rol', 'Vaqt', 'PII mask'],
        citations.map((citation) => [
            citation.httpStatus,
            citation.endpoint,
            Object.keys(citation.query).length ? JSON.stringify(citation.query) : '—',
            citation.role,
            citation.fetchedAt.slice(11, 19),
            citation.redactions
        ])
    )
}

async function cmdAgents() {
    const system = createSystem()
    const rows = system.registry.all().map((agent) => [
        agent.id,
        agent.name,
        agent.credentialRole,
        agent.capabilities.length,
        agent.capabilities.reduce((sum, capability) => sum + capability.endpoints.length, 0),
        agent.permissions.length
    ])
    console.log(`\nMARS AIOS — ${system.registry.all().length} agent, ${system.registry.endpoints().length} unikal endpoint\n`)
    table(['ID', 'Nomi', 'MARS roli', 'Capability', 'Endpoint', 'Ruxsat'], rows)
    console.log('\nKernel:', JSON.stringify(system.registry.kernelFingerprint()))
    console.log('Har bir agent pasporti:', `${config.dataDir}/passports/`)
}

async function cmdRun() {
    const [agentId, capabilityId] = positional
    if (!agentId || !capabilityId) {
        console.error('Foydalanish: npm run run -- <agent> <capability> --branch=<id> --month=YYYY-MM')
        process.exitCode = 1
        return
    }
    const system = createSystem()
    const manifest = system.registry.get(agentId)
    const human = await resolveHuman({ role: manifest.credentialRole, vault: system.vault })
    const delegation = system.identity.issueDelegation({
        manifest,
        human,
        purpose: flags.purpose || 'operations',
        ttlSeconds: config.delegationTtlSeconds
    })
    const input = {}
    for (const [key, value] of Object.entries(flags)) {
        if (['json', 'purpose', 'live'].includes(key)) continue
        input[key === 'branch' ? 'branchId' : key] = value
    }
    const result = await system.runtime.invoke({ agentId, capabilityId, input, delegation })
    console.log(`\n${manifest.name} · ${capabilityId} → ${result.status} (${result.latencyMs} ms)`)
    console.log('Delegatsiya:', result.delegationId || '—')
    console.log('\nManbalar:')
    printCitations(result.citations)
    if (result.denials.length) {
        console.log('\nRad etilgan qadamlar:')
        for (const denial of result.denials) console.log(`  - ${denial.endpoint || denial.stage}: ${denial.reason}`)
    }
    if (result.error) console.log('\nXato:', result.error)
    if (flags.json) console.log('\n', JSON.stringify(result.data, null, 2))
    else console.log('\nKalitlar:', Object.keys(result.data).join(', ') || '—')
    console.log('\nNazorat holati:', JSON.stringify(system.state.summary()))
}

async function cmdDemo() {
    const system = createSystem()
    const branchA = '64b000000000000000000001'
    const branchB = '64b000000000000000000002'
    console.log('\n=== MARS AIOS demo (simulyatsiya; production ma’lumot o‘qilmaydi) ===')
    console.log('Kernel:', JSON.stringify(system.registry.kernelFingerprint()))

    console.log('\n1) RBAC — rol faqat o‘z capability’larini oladi')
    table(['Agent', 'MARS roli', 'Ruxsatlar', 'agent manifest ⊆ rol'],
        system.registry.all().map((agent) => {
            const granted = permissionsForRole(agent.credentialRole)
            const allowed = agent.permissions.every((permission) => granted.includes('*') || granted.includes(permission))
            return [agent.id, agent.credentialRole, agent.permissions.length, allowed ? 'HA' : "YO'Q"]
        }))

    console.log('\n2) ABAC — bir xil RBAC, har xil atribut natijasi')
    const future = new Date(Date.now() + 3600_000).toISOString()
    const bm = sandboxHuman({ role: 'bm', branchId: branchA })
    const mentor = sandboxHuman({ role: 'mentor', branchId: branchA, groupIds: ['g1'] })
    const parent = sandboxHuman({ role: 'parent', branchId: branchA, childIds: ['c1'] })
    const finance = sandboxHuman({ role: 'financeManager', branchId: branchA })

    const gate = (subject, resource, permission, environment = {}) => evaluateAbac({
        subject: {
            ...subject,
            agentId: 'sim',
            delegationId: 'dlg_sim',
            delegationExpiresAt: future,
            permissions: permissionsForRole(subject.role)
        },
        resource,
        action: { type: environment.actionType || 'read', permission },
        environment: {
            now: new Date().toISOString(),
            hour: 10,
            agentId: 'sim',
            purpose: 'operations',
            a2aDepth: 0,
            includePersonalData: false,
            ...environment
        }
    })

    const scenarios = [
        ['bm — o‘z filiali', gate(bm, { branchId: branchA }, 'branch.overview')],
        ['bm — boshqa filial', gate(bm, { branchId: branchB }, 'branch.overview')],
        ['mentor — o‘z guruhi', gate(mentor, { branchId: branchA, groupId: 'g1' }, 'mentor.dashboard')],
        ['mentor — begona guruh', gate(mentor, { branchId: branchA, groupId: 'g2' }, 'mentor.dashboard')],
        ['parent — o‘z farzandi', gate(parent, { branchId: branchA, childId: 'c1' }, 'parent.child_summary')],
        ['parent — begona farzand', gate(parent, { branchId: branchA, childId: 'c2' }, 'parent.child_summary')],
        ['raw PII so‘rovi', gate(bm, { branchId: branchA }, 'branch.overview', { includePersonalData: true })],
        ['muddati o‘tgan delegatsiya', (() => {
            const subject = { ...bm, agentId: 'sim', delegationId: 'dlg_exp', delegationExpiresAt: new Date(Date.now() - 60_000).toISOString(), permissions: permissionsForRole('bm') }
            return evaluateAbac({
                subject,
                resource: { branchId: branchA },
                action: { type: 'read', permission: 'branch.overview' },
                environment: { now: new Date().toISOString(), hour: 10, agentId: 'sim', purpose: 'operations', a2aDepth: 0, includePersonalData: false }
            })
        })()],
        ['ish vaqti 23:00', gate(bm, { branchId: branchA }, 'branch.overview', { hour: 23 })],
        ['moliya — noto‘g‘ri maqsad', gate(finance, { branchId: branchA }, 'finance.overview', { purpose: 'marketing' })],
        ['moliya — to‘g‘ri maqsad', gate(finance, { branchId: branchA }, 'finance.overview', { purpose: 'reconciliation' })],
        ['yozuv amali (POST)', gate(bm, { branchId: branchA }, 'branch.overview', { actionType: 'write' })]
    ]
    table(['Ssenariy', 'Natija', 'Sabab'],
        scenarios.map(([label, decision]) => [label, decision.allow ? 'ALLOW' : 'DENY', decision.reason.split(' | ')[0]]))

    console.log('\n3) A2A — imkoniyat bo‘yicha topish va pasaytirilgan delegatsiya')
    const owner = sandboxHuman({ role: 'owner', branchId: branchA })
    const signal = system.registry.get('signal')
    const signalGrant = system.identity.issueDelegation({ manifest: signal, human: owner, purpose: 'operations' })
    const routed = await system.bus.ask({
        fromAgent: 'signal',
        capability: 'branch.retention',
        input: { branchId: branchA },
        delegation: signalGrant,
        dryRun: true
    })
    console.log(`  signal → branch.retention  routedTo=${routed.routedTo || '—'}  status=${routed.result?.status || routed.reason}`)
    if (routed.candidates) console.log('  nomzodlar:', routed.candidates.map((candidate) => `${candidate.agentId} (${candidate.score})`).join(', '))
    const blocked = await system.bus.ask({
        fromAgent: 'guardian',
        capability: 'branch.retention',
        input: { branchId: branchA },
        delegation: signalGrant,
        dryRun: true
    })
    console.log(`  guardian → branch.retention  ${blocked.reason || blocked.result?.status} (manifest ruxsat bermaydi)`)

    console.log('\n4) State — har bir qadam validatsiyalangan FSM')
    console.log(' ', JSON.stringify(system.state.summary()))
    const last = [...system.state.tasks.values()].slice(-1)[0]
    if (last) console.log(`  oxirgi task ${last.id}: ${last.status}, ${last.steps.length} qadam`)

    console.log('\n5) Memory — bir marta ko‘rgan narsa fakt bo‘lmaydi')
    const first = system.memory.observe({ key: 'demo.repeated_signal', value: 'attendance-risk', tags: ['demo'], sourceRun: 'demo-run-1' })
    const second = system.memory.observe({ key: 'demo.repeated_signal', value: 'attendance-risk', tags: ['demo'], sourceRun: 'demo-run-2' })
    console.log(`  1-kuzatuv: confidence=${first.fact.confidence.toFixed(2)} promoted=${first.promoted}`)
    console.log(`  2-kuzatuv: confidence=${second.fact.confidence.toFixed(2)} promoted=${second.promoted}`)
    console.log('  Memory:', JSON.stringify(system.memory.stats()))

    console.log('\n6) Self-improvement — ball, trend va inson tasdig‘ini talab qiladigan takliflar')
    console.log('  Capability scorelar:', Object.keys(system.memory.capabilityScores).length
        ? JSON.stringify(system.memory.capabilityScores)
        : 'hali real run yo‘q (demo dry-run)')
    console.log('  Takliflar:', system.improvement.proposals.length)
    console.log('\nLive run uchun: .aios/credentials.json yoki AIOS_CREDENTIALS, keyin `npm run run -- atlas analytics.branch_health --branch=<id>`')
    console.log('Endpoint auditi: `npm run verify`\n')
}

async function cmdReport() {
    const system = createSystem()
    const stats = system.memory.stats()
    console.log('\n=== AIOS holat hisoboti (lokal memory) ===')
    console.log('Memory:', JSON.stringify(stats))
    console.log('State:', JSON.stringify(system.state.summary()))
    const scores = Object.values(system.memory.capabilityScores).sort((a, b) => b.score - a.score)
    if (scores.length) {
        console.log('\nCapability ishonchliligi (EWMA):')
        table(['Agent', 'Capability', 'Ball', 'Namuna'], scores.map((row) => [row.agentId, row.capability, row.score, row.samples]))
    }
    const facts = [...system.memory.semantics].sort((a, b) => b.confidence - a.confidence).slice(0, 10)
    if (facts.length) {
        console.log('\nSemantik xotira (top 10):')
        table(['Fakt', 'Qiymat', 'Ishonch', 'Kuzatuv'], facts.map((fact) => [
            fact.key,
            JSON.stringify(fact.value).slice(0, 60),
            fact.confidence.toFixed(2),
            fact.observations
        ]))
    }
    const lastEpisodes = system.memory.episodes.slice(-5).reverse()
    if (lastEpisodes.length) {
        console.log('\nOxirgi runlar:')
        table(['Vaqt', 'Agent', 'Capability', 'Holat', 'Ball'], lastEpisodes.map((episode) => [
            episode.at.slice(0, 19).replace('T', ' '),
            episode.agentId,
            episode.capability,
            episode.status,
            episode.score
        ]))
    }
    console.log('')
}

function cmdVerify() {
    const result = spawnSync(process.execPath, ['scripts/verify-endpoints.js', ...rest], { stdio: 'inherit' })
    process.exitCode = result.status === null ? 1 : result.status
}

const commands = {
    agents: cmdAgents,
    run: cmdRun,
    demo: cmdDemo,
    report: cmdReport,
    verify: cmdVerify
}

const handler = commands[command]
if (!handler) {
    console.log(`MARS AIOS — buyruqlar:
  npm run agents                 agentlar va pasportlar
  npm run demo                   RBAC/ABAC/State/Memory/A2A simulyatsiyasi
  npm run run -- <agent> <cap>   real MARS API'ga read-only run
  npm run report                 memory, state va self-improvement hisoboti
  npm run verify                 endpoint auditi (statik + live)`)
    process.exitCode = command ? 1 : 0
} else {
    await handler()
}
