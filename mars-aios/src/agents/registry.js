import fs from 'node:fs'
import path from 'node:path'
import { config } from '../config.js'
import { IdentityKernel } from '../identity/identity.js'

const MANIFEST_DIR = path.join(import.meta.dirname, 'manifests')

const REQUIRED = ['id', 'name', 'title', 'did', 'version', 'credentialRole', 'permissions', 'capabilities']

function validate(manifest, file) {
    for (const field of REQUIRED) {
        if (manifest[field] === undefined) throw new Error(`${file}: "${field}" maydoni yo'q`)
    }
    if (!manifest.did.startsWith('did:mars:agent:')) throw new Error(`${file}: DID formati noto'g'ri`)
    if (!Array.isArray(manifest.capabilities) || manifest.capabilities.length === 0) {
        throw new Error(`${file}: kamida bitta capability kerak`)
    }
    const ids = new Set()
    for (const capability of manifest.capabilities) {
        if (ids.has(capability.id)) throw new Error(`${file}: capability takrorlangan: ${capability.id}`)
        ids.add(capability.id)
        if (!capability.description) throw new Error(`${file}: ${capability.id} tavsifi yo'q`)
        for (const endpoint of capability.endpoints) {
            if (endpoint.method !== 'GET') {
                throw new Error(`${file}: ${capability.id} — AIOS faqat GET ishlatadi (${endpoint.method} ${endpoint.path})`)
            }
            if (!endpoint.path.startsWith('/api/')) {
                throw new Error(`${file}: ${capability.id} — endpoint "/api/" bilan boshlanishi kerak`)
            }
            if (!manifest.permissions.includes(endpoint.permission)) {
                throw new Error(`${file}: ${endpoint.path} ruxsati manifest permissions ichida emas`)
            }
        }
    }
    return manifest
}

export class AgentRegistry {
    constructor({ dir = MANIFEST_DIR, identity = new IdentityKernel() } = {}) {
        this.identity = identity
        this.manifests = new Map()
        this.passports = new Map()
        if (!fs.existsSync(dir)) throw new Error(`Manifest papkasi topilmadi: ${dir}`)
        for (const file of fs.readdirSync(dir).filter((name) => name.endsWith('.agent.json')).sort()) {
            const manifest = validate(JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8')), file)
            this.manifests.set(manifest.id, manifest)
        }
        for (const manifest of this.manifests.values()) {
            this.passports.set(manifest.id, this.#passportFor(manifest))
        }
    }

    #passportFor(manifest) {
        const file = path.join(this.identity.dir, 'passports', `${manifest.id}.json`)
        try {
            const existing = JSON.parse(fs.readFileSync(file, 'utf8'))
            if (this.identity.verifyPassport(existing, manifest).valid) return existing
        } catch {
            // issue below
        }
        return this.identity.issuePassport(manifest)
    }

    get(id) {
        const manifest = this.manifests.get(id)
        if (!manifest) throw new Error(`Agent topilmadi: ${id}`)
        return manifest
    }

    all() {
        return [...this.manifests.values()]
    }

    passport(id) {
        return this.passports.get(id)
    }

    capabilities() {
        return this.all().flatMap((agent) => agent.capabilities.map((capability) => ({
            agentId: agent.id,
            agentName: agent.name,
            capability: capability.id,
            description: capability.description
        })))
    }

    /** Every path any agent is allowed to call. Used as client allowlist. */
    endpointAllowlist() {
        return new Set(this.all().flatMap((agent) =>
            agent.capabilities.flatMap((capability) =>
                capability.endpoints.map((endpoint) => endpoint.path))))
    }

    endpoints() {
        const map = new Map()
        for (const agent of this.all()) {
            for (const capability of agent.capabilities) {
                for (const endpoint of capability.endpoints) {
                    const key = endpoint.path
                    const existing = map.get(key) || { ...endpoint, agents: [], capabilities: [] }
                    if (!existing.agents.includes(agent.id)) existing.agents.push(agent.id)
                    existing.capabilities.push(`${agent.id}:${capability.id}`)
                    map.set(key, existing)
                }
            }
        }
        return [...map.values()]
    }

    /** A2A discovery: best-scoring agent for a capability. */
    discover(capabilityId, { exclude = null, memory = null } = {}) {
        return this.capabilities()
            .filter((entry) => entry.capability === capabilityId && entry.agentId !== exclude)
            .map((entry) => ({
                ...entry,
                score: memory ? memory.capabilityScore(entry.agentId, entry.capability) : 0.5
            }))
            .sort((a, b) => b.score - a.score)
    }

    assertCanCallManifest(caller, capabilityId) {
        const a2a = caller.a2a || {}
        const allowed = a2a.calls || []
        return allowed.some((pattern) =>
            pattern === '*' || pattern === capabilityId
            || (pattern.endsWith('*') && capabilityId.startsWith(pattern.slice(0, -1))))
    }

    kernelFingerprint() {
        return this.identity.issueKernelFingerprint()
    }
}

export { MANIFEST_DIR, config }
