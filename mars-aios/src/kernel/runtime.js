import { config } from '../config.js'
import { evaluateAbac } from '../policy/abac.js'
import { redact } from '../policy/pii.js'
import { rbacCheck } from '../policy/rbac.js'

/**
 * The runtime guard pipeline. Nothing reaches MARS without passing through it:
 *
 *   passport -> delegation -> RBAC -> ABAC -> allowlist -> API -> PII -> state
 *
 * Every call produces citations (endpoint, query, status, time) because the
 * organization does not accept an unsourced number.
 */
export class AgentRuntime {
    constructor({ registry, identity, vault, state, memory, api, improvement = null, bus = null }) {
        this.registry = registry
        this.identity = identity
        this.vault = vault
        this.state = state
        this.memory = memory
        this.api = api
        this.improvement = improvement
        this.bus = bus
        if (bus) bus.attachRuntime(this)
    }

    #resourceFor(endpoint, input, delegation) {
        return {
            branchId: input.branchId ?? delegation.scope?.branchId ?? null,
            groupId: input.groupId ?? null,
            childId: input.childId ?? null,
            studentId: input.studentId ?? null,
            endpoint: endpoint.path,
            dataClass: endpoint.permission.startsWith('finance') ? 'financial' : 'operational'
        }
    }

    async invoke({
        agentId,
        capabilityId,
        input = {},
        delegation,
        intent = null,
        depth = 0,
        dryRun = false,
        parentTaskId = null
    }) {
        const startedAt = Date.now()
        const manifest = this.registry.get(agentId)
        const capability = manifest.capabilities.find((entry) => entry.id === capabilityId)
        if (!capability) throw new Error(`${agentId} agentida "${capabilityId}" capability yo'q`)

        const task = this.state.create({ agentId, capability: capabilityId, intent, parentTaskId, attributes: { depth, dryRun } })

        // 1. Identity: passport must match the manifest and the signature must verify.
        const passport = this.registry.passport(agentId)
        const passportCheck = this.identity.verifyPassport(passport, manifest)
        if (!passportCheck.valid) {
            this.state.deny(task, { stage: 'identity', reason: passportCheck.reason })
            this.state.transition(task, 'denied', { reason: passportCheck.reason })
            return this.#fail(task, startedAt, `identity: ${passportCheck.reason}`)
        }

        // 2. Delegation: signed by the kernel, bound to this agent, not expired.
        const delegationCheck = this.identity.verifyDelegation(delegation, { agentId })
        if (!delegationCheck.valid) {
            this.state.deny(task, { stage: 'delegation', reason: delegationCheck.reason })
            this.state.transition(task, 'denied', { reason: delegationCheck.reason })
            return this.#fail(task, startedAt, `delegation: ${delegationCheck.reason}`)
        }
        const grant = delegationCheck.delegation

        const subject = {
            humanId: grant.subject.humanId,
            role: grant.subject.role,
            branchId: grant.subject.branchId,
            groupIds: grant.subject.groupIds || [],
            childIds: grant.subject.childIds || [],
            agentId,
            permissions: grant.permissions,
            delegationId: grant.id,
            delegationExpiresAt: grant.expiresAt
        }
        const environment = {
            now: new Date().toISOString(),
            hour: new Date().getHours(),
            agentId,
            purpose: grant.purpose || 'operations',
            a2aDepth: depth,
            includePersonalData: false
        }

        this.state.transition(task, 'authorized')

        // 3. RBAC — capability must be inside the delegation's permission set.
        if (!capability.endpoints.every((endpoint) => subject.permissions.includes(endpoint.permission))) {
            const reason = `delegatsiya "${capabilityId}" uchun to'liq ruxsat bermagan`
            this.state.deny(task, { stage: 'rbac', reason })
            this.state.transition(task, 'denied', { reason })
            return this.#fail(task, startedAt, reason)
        }

        this.state.transition(task, 'planned')
        const plan = capability.endpoints.map((endpoint) => {
            const rbac = rbacCheck(subject.role, endpoint.permission)
            const abac = evaluateAbac({
                subject,
                resource: this.#resourceFor(endpoint, input, grant),
                action: { type: 'read', permission: endpoint.permission },
                environment
            })
            return { endpoint, rbac, abac }
        })
        this.state.step(task, { stage: 'plan', endpoints: plan.map((entry) => entry.endpoint.path), allow: plan.every((entry) => entry.rbac.allow && entry.abac.allow) })

        if (dryRun) {
            const blocked = plan.filter((entry) => !entry.rbac.allow || !entry.abac.allow)
            this.state.transition(task, 'executing')
            this.state.transition(task, 'validating')
            const status = blocked.length === plan.length ? 'denied' : 'completed'
            if (status === 'denied') this.state.transition(task, 'denied', { reason: 'barcha endpointlar siyosat bilan bloklandi' })
            else this.state.transition(task, 'completed')
            return {
                taskId: task.id,
                agentId,
                capability: capabilityId,
                status,
                dryRun: true,
                plan: plan.map((entry) => ({
                    endpoint: entry.endpoint.path,
                    permission: entry.endpoint.permission,
                    rbac: entry.rbac.allow,
                    abac: entry.abac.allow,
                    reason: entry.abac.allow ? entry.rbac.reason : entry.abac.reason
                })),
                data: {},
                citations: [],
                denials: blocked.map((entry) => ({ endpoint: entry.endpoint.path, reason: entry.abac.reason })),
                latencyMs: Date.now() - startedAt
            }
        }

        if (plan.every((entry) => !entry.rbac.allow)) {
            const reason = plan.find((entry) => !entry.rbac.allow)?.rbac.reason || 'RBAC ruxsat bermadi'
            this.state.deny(task, { stage: 'rbac', reason })
            this.state.transition(task, 'denied', { reason })
            return this.#fail(task, startedAt, reason)
        }

        this.state.transition(task, 'executing')

        const data = {}
        const citations = []
        const denials = []
        let token
        try {
            token = await this.vault.tokenFor(manifest.credentialRole)
        } catch (error) {
            this.state.transition(task, 'failed', { reason: error.message })
            return this.#fail(task, startedAt, error.message)
        }

        for (const entry of plan) {
            const { endpoint, rbac, abac } = entry
            if (!rbac.allow || !abac.allow) {
                const reason = !rbac.allow ? rbac.reason : abac.reason
                denials.push({ endpoint: endpoint.path, stage: !rbac.allow ? 'rbac' : 'abac', reason })
                this.state.deny(task, { stage: 'policy', endpoint: endpoint.path, reason })
                continue
            }

            const query = {}
            for (const name of endpoint.query || []) {
                if (input[name] !== undefined) query[name] = input[name]
            }
            const pathParams = {}
            for (const name of endpoint.pathParams || []) pathParams[name] = input[name]

            let response = await this.api.get(endpoint.path, { query, pathParams, token })
            if (response.status === 401) {
                token = await this.vault.refresh(manifest.credentialRole)
                response = await this.api.get(endpoint.path, { query, pathParams, token })
            }
            const fetchedAt = new Date().toISOString()

            if (!response.ok) {
                this.state.step(task, { stage: 'api', endpoint: endpoint.path, status: response.status, error: response.error || response.data?.message })
                denials.push({ endpoint: endpoint.path, stage: 'backend', reason: `HTTP ${response.status} ${response.data?.message || ''}`.trim() })
                continue
            }

            const stats = { masked: 0 }
            const safe = redact(response.data, { mode: config.piiMode, stats })
            data[endpoint.path] = safe
            const citation = {
                method: 'GET',
                endpoint: endpoint.path,
                query,
                pathParams,
                role: manifest.credentialRole,
                agentId,
                taskId: task.id,
                httpStatus: response.status,
                fetchedAt,
                purpose: endpoint.purpose,
                redactions: stats.masked
            }
            citations.push(citation)
            this.state.step(task, { stage: 'api', endpoint: endpoint.path, status: response.status, redactions: stats.masked })
        }

        const completed = citations.length > 0
        this.state.transition(task, 'validating')
        const result = {
            taskId: task.id,
            agentId,
            agentName: manifest.name,
            capability: capabilityId,
            status: completed ? 'completed' : 'failed',
            data,
            citations,
            denials,
            delegationId: grant.id,
            latencyMs: Date.now() - startedAt,
            fetchedAt: new Date().toISOString()
        }
        if (completed) this.state.transition(task, 'completed')
        else this.state.transition(task, 'failed', { reason: denials.map((entry) => entry.reason).join(' | ') || 'manba javob bermadi' })
        this.state.complete(task, { status: result.status, endpoints: citations.length })

        // 4. Memory + self-improvement are part of every run, not an afterthought.
        const episode = this.memory.recordEpisode({
            taskId: task.id,
            agentId,
            capability: capabilityId,
            status: result.status,
            endpoints: citations.map((citation) => citation.endpoint),
            denials: denials.map((denial) => denial.endpoint),
            latencyMs: result.latencyMs,
            score: this.#score(result)
        })
        if (this.improvement) this.improvement.reflect(result, episode)

        return result
    }

    #score(result) {
        const total = result.citations.length + result.denials.length
        if (total === 0) return 0
        const successRatio = result.citations.length / total
        const latencyPenalty = Math.min(0.2, Math.max(0, (result.latencyMs - 4000) / 20000))
        const denialPenalty = Math.min(0.3, result.denials.length * 0.05)
        return Number(Math.max(0, Math.min(1, successRatio - latencyPenalty - denialPenalty)).toFixed(3))
    }

    #fail(task, startedAt, reason) {
        return {
            taskId: task.id,
            agentId: task.agentId,
            capability: task.capability,
            status: 'failed',
            data: {},
            citations: [],
            denials: task.denials,
            error: reason,
            latencyMs: Date.now() - startedAt
        }
    }
}
