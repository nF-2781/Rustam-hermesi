import fs from 'node:fs'
import { config, dataPath } from '../config.js'
import { newId, sign, verify } from '../lib/crypto.js'

/**
 * A2A (Agent to Agent) layer.
 *
 * An envelope is a signed, bounded request. Three guarantees:
 *   - the caller may only request capabilities explicitly listed in its manifest
 *   - the target gets a *derived* delegation (attenuated permissions, same human)
 *   - depth and fan-out are bounded, so agents cannot loop or amplify
 */
export class MessageBus {
    constructor({ registry, identity, memory, maxDepth = config.a2aMaxDepth, transcriptFile = dataPath('a2a.ndjson') }) {
        this.registry = registry
        this.identity = identity
        this.memory = memory
        this.maxDepth = maxDepth
        this.transcriptFile = transcriptFile
        this.runtime = null
        this.history = []
    }

    attachRuntime(runtime) {
        this.runtime = runtime
        return this
    }

    #record(entry) {
        const record = { at: new Date().toISOString(), ...entry }
        this.history.push(record)
        try {
            fs.appendFileSync(this.transcriptFile, `${JSON.stringify(record)}\n`)
        } catch {
            // transcript is observability, not correctness
        }
        return record
    }

    envelope({ from, to, capability, input, depth, correlationId, delegationId }) {
        const payload = {
            id: newId('msg'),
            type: 'request',
            from,
            to,
            capability,
            input,
            depth,
            correlationId,
            delegationId,
            sentAt: new Date().toISOString()
        }
        return { ...payload, signature: sign(payload, this.identity.agentPrivateKey(from)) }
    }

    verifyEnvelope(envelope) {
        const { signature, ...payload } = envelope
        return verify(payload, signature, this.identity.agentPublicKey(payload.from))
    }

    async ask({ fromAgent, capability, input = {}, delegation, depth = 0, correlationId = null, dryRun = false }) {
        if (!this.runtime) throw new Error('MessageBus runtime bilan bog‘lanmagan')
        const caller = this.registry.get(fromAgent)
        const correlation = correlationId || newId('corr')

        if (depth >= this.maxDepth) {
            return this.#record({ type: 'blocked', reason: 'depth-limit', fromAgent, capability, depth, correlationId: correlation })
        }
        if (!this.registry.assertCanCallManifest(caller, capability)) {
            return this.#record({
                type: 'blocked',
                reason: 'manifest does not allow this A2A call',
                fromAgent,
                capability,
                correlationId: correlation
            })
        }

        const candidates = this.registry.discover(capability, { exclude: fromAgent, memory: this.memory })
        if (candidates.length === 0) {
            return this.#record({ type: 'blocked', reason: 'no agent publishes capability', capability, correlationId: correlation })
        }
        const target = this.registry.get(candidates[0].agentId)
        const derived = this.identity.deriveDelegation(delegation, target)
        if (!derived) {
            return this.#record({ type: 'blocked', reason: 'delegation cannot be attenuated', capability, correlationId: correlation })
        }

        const envelope = this.envelope({
            from: fromAgent,
            to: target.id,
            capability,
            input,
            depth: depth + 1,
            correlationId: correlation,
            delegationId: derived.id
        })
        this.#record({ type: 'request', envelope, score: candidates[0].score })

        const result = await this.runtime.invoke({
            agentId: target.id,
            capabilityId: capability,
            input,
            delegation: derived,
            intent: `a2a:${fromAgent}`,
            depth: depth + 1,
            dryRun
        })
        this.#record({ type: 'response', from: target.id, to: fromAgent, capability, status: result.status, taskId: result.taskId, correlationId: correlation })

        return {
            correlationId: correlation,
            routedTo: target.id,
            candidates: candidates.map((entry) => ({ agentId: entry.agentId, score: entry.score })),
            result
        }
    }
}
