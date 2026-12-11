import fs from 'node:fs'
import path from 'node:path'
import { config, dataPath, ensureDataDir } from '../config.js'
import { expandPermissions } from '../policy/rbac.js'
import { canonical, generateKeyPair, newId, sha256, sign, verify } from '../lib/crypto.js'

/**
 * Identity layer.
 *
 * Two identity kinds exist and both are first-class:
 *   - Human principal: a MARS LMS account, proven by the backend JWT and
 *     resolved through GET /api/auth/me. The AIOS never stores passwords or
 *     invents human identities.
 *   - Agent principal: a DID (did:mars:agent:<id>) with an Ed25519 keypair,
 *     a signed passport derived from its capability manifest, and a bounded
 *     delegation grant from a human.
 *
 * Effective authority = RBAC(role) ∩ manifest permissions ∩ delegation ∩ ABAC.
 * An agent can never grant itself more than the human who delegated to it.
 */

const readJson = (file) => {
    try {
        return JSON.parse(fs.readFileSync(file, 'utf8'))
    } catch {
        return null
    }
}

const writeJson = (file, value) => {
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, JSON.stringify(value, null, 2))
}

export class IdentityKernel {
    constructor({ dir = config.dataDir } = {}) {
        this.dir = dir
        ensureDataDir()
        this.keysDir = path.join(dir, 'keys')
        this.kernelKeys = this.#loadOrCreateKey('kernel')
    }

    #loadOrCreateKey(id) {
        const file = path.join(this.keysDir, `${id}.json`)
        const existing = readJson(file)
        if (existing) return existing
        const keys = generateKeyPair()
        writeJson(file, keys)
        return keys
    }

    agentPublicKey(agentId) {
        return this.#loadOrCreateKey(agentId).publicKey
    }

    agentPrivateKey(agentId) {
        return this.#loadOrCreateKey(agentId).privateKey
    }

    /** Passport binds identity to the exact capability/endpoint surface. */
    issuePassport(manifest, { ttlHours = config.passportTtlHours } = {}) {
        const payload = {
            did: manifest.did,
            agentId: manifest.id,
            name: manifest.name,
            title: manifest.title,
            version: manifest.version,
            issuer: config.kernel.issuer,
            owner: manifest.owner || config.kernel.name,
            credentialRole: manifest.credentialRole,
            permissions: [...manifest.permissions].sort(),
            capabilities: manifest.capabilities.map((capability) => capability.id).sort(),
            endpointsDigest: sha256(manifest.capabilities.flatMap((capability) => capability.endpoints)),
            issuedAt: new Date().toISOString(),
            expiresAt: new Date(Date.now() + ttlHours * 3600_000).toISOString()
        }
        const passport = { ...payload, publicKey: this.agentPublicKey(manifest.id), signature: null }
        passport.signature = sign(payload, this.kernelKeys.privateKey)
        writeJson(path.join(this.dir, 'passports', `${manifest.id}.json`), passport)
        return passport
    }

    verifyPassport(passport, manifest) {
        const { signature, publicKey, ...payload } = passport
        if (!verify(payload, signature, this.kernelKeys.publicKey)) {
            return { valid: false, reason: 'passport signature invalid' }
        }
        if (manifest) {
            if (payload.did !== manifest.did
                || payload.endpointsDigest !== sha256(manifest.capabilities.flatMap((capability) => capability.endpoints))
                || payload.permissions.join() !== [...manifest.permissions].sort().join()) {
                return { valid: false, reason: 'passport does not match manifest (capability drift)' }
            }
        }
        if (payload.expiresAt <= new Date().toISOString()) {
            return { valid: false, reason: 'passport expired' }
        }
        return { valid: true, passport: payload }
    }

    /**
     * Human -> agent delegation. The human's role/branch come from the MARS
     * backend, never from agent input. TTL and permission intersection are
     * enforced again by ABAC at call time.
     */
    issueDelegation({ manifest, human, ttlSeconds = config.delegationTtlSeconds, purpose = 'operations' }) {
        // The grant carries the human's whole authority (expanded, not '*'):
        // the agent's manifest is what limits which of it the agent can use.
        const permissions = expandPermissions(human.permissions || [])
        const now = new Date()
        const payload = {
            id: newId('dlg'),
            agentId: manifest.id,
            did: manifest.did,
            subject: {
                humanId: human.id,
                role: human.role,
                branchId: human.branchId || null,
                groupIds: human.groupIds || [],
                childIds: human.childIds || []
            },
            permissions,
            scope: { branchId: human.branchId || null },
            purpose,
            issuedAt: now.toISOString(),
            expiresAt: new Date(now.getTime() + ttlSeconds * 1000).toISOString(),
            issuer: config.kernel.issuer
        }
        const delegation = { ...payload, signature: sign(payload, this.kernelKeys.privateKey) }
        writeJson(path.join(this.dir, 'delegations', `${payload.id}.json`), delegation)
        return delegation
    }

    verifyDelegation(delegation, { agentId, now = new Date() } = {}) {
        const { signature, ...payload } = delegation
        if (!verify(payload, signature, this.kernelKeys.publicKey)) {
            return { valid: false, reason: 'delegation signature invalid' }
        }
        if (agentId && payload.agentId !== agentId) {
            return { valid: false, reason: 'delegation issued to another agent' }
        }
        if (payload.expiresAt <= now.toISOString()) {
            return { valid: false, reason: 'delegation expired' }
        }
        return { valid: true, delegation: payload }
    }

    /**
     * Capability attenuation for A2A: the target agent receives a new grant
     * with the intersection of the parent grant and its own manifest, never
     * the parent grant itself.
     */
    deriveDelegation(parentDelegation, targetManifest) {
        const checked = this.verifyDelegation(parentDelegation)
        if (!checked.valid) return null
        const parent = checked.delegation
        const permissions = targetManifest.permissions.filter((permission) => expandPermissions(parent.permissions).includes(permission))
        if (permissions.length === 0) return null
        const now = new Date()
        const parentExpiry = new Date(parent.expiresAt).getTime()
        const expiresAt = new Date(Math.min(parentExpiry, now.getTime() + config.delegationTtlSeconds * 1000)).toISOString()
        const payload = {
            ...parent,
            id: newId('dlg'),
            agentId: targetManifest.id,
            did: targetManifest.did,
            permissions,
            derivedFrom: parent.id,
            issuedAt: now.toISOString(),
            expiresAt
        }
        const delegation = { ...payload, signature: sign(payload, this.kernelKeys.privateKey) }
        writeJson(path.join(this.dir, 'delegations', `${payload.id}.json`), delegation)
        return delegation
    }

    issueKernelFingerprint() {
        return {
            issuer: config.kernel.issuer,
            algorithm: 'ed25519',
            publicKeyFingerprint: sha256(this.kernelKeys.publicKey).slice(0, 32)
        }
    }
}

export const canonicalManifest = (manifest) => canonical(manifest)
