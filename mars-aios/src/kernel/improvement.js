import { config } from '../config.js'

/**
 * Self-improvement layer.
 *
 * This is deliberately narrow and auditable instead of a magic "learning"
 * claim. Each run produces:
 *   1. a score (success ratio, latency, policy denials) that feeds A2A routing
 *   2. endpoint reliability facts (repeated 403/404 becomes a manifest proposal)
 *   3. metric trend facts (a number that moved >20% between two runs)
 *   4. policy-denial facts that become human-approved policy proposals
 *
 * No policy or manifest is ever mutated automatically. The system proposes;
 * a human approves. That is the difference between self-improvement and
 * self-escalation.
 */
const numericLeaves = (value, prefix = '', output = {}) => {
    if (Object.keys(output).length >= 25) return output
    if (typeof value === 'number' && Number.isFinite(value)) {
        output[prefix] = value
        return output
    }
    if (Array.isArray(value)) {
        output[`${prefix}.length`] = value.length
        return output
    }
    if (value && typeof value === 'object') {
        for (const [key, nested] of Object.entries(value)) {
            if (['_id', 'id', 'phone', 'fullname'].includes(key)) continue
            numericLeaves(nested, prefix ? `${prefix}.${key}` : key, output)
        }
    }
    return output
}

export class SelfImprovement {
    constructor({ memory }) {
        this.memory = memory
        this.proposals = []
    }

    reflect(result, episode) {
        const observedAt = result.fetchedAt || new Date().toISOString()

        // 1. endpoint reliability
        for (const citation of result.citations) {
            this.memory.observe({
                key: `endpoint.reliability.${citation.endpoint}`,
                value: 'ok',
                tags: ['reliability', result.agentId],
                sourceRun: result.taskId,
                confidence: 0.7
            })
        }
        for (const denial of result.denials) {
            const isBackend = denial.stage === 'backend'
            const key = isBackend
                ? `endpoint.gap.${result.agentId}.${denial.endpoint}`
                : `policy.denial.${denial.stage}.${result.agentId}.${denial.endpoint}`
            const { fact } = this.memory.observe({
                key,
                value: denial.reason,
                tags: ['improvement', result.agentId, denial.stage],
                sourceRun: result.taskId,
                confidence: 0.6
            })
            if (fact.observations >= 2 && !this.proposals.some((proposal) => proposal.key === key)) {
                this.proposals.push({
                    key,
                    at: observedAt,
                    kind: isBackend ? 'manifest-review' : 'policy-review',
                    agentId: result.agentId,
                    message: isBackend
                        ? `${denial.endpoint} backendda rad etildi — manifestdagi rol yoki ruxsatni tekshirish kerak`
                        : `${denial.endpoint} siyosat bilan bloklandi (${denial.stage}) — qoida yoki delegatsiya hajmini ko'rib chiqish kerak`,
                    requiresHumanApproval: true
                })
            }
        }

        // 2. metric trends across consecutive runs of the same capability
        const previous = [...this.memory.episodes]
            .reverse()
            .find((entry) => entry.id !== episode.id
                && entry.agentId === result.agentId
                && entry.capability === result.capability
                && entry.metrics)

        const metrics = {}
        for (const [endpoint, payload] of Object.entries(result.data)) {
            const leaves = numericLeaves(payload, endpoint.replace(/^\/api\//, '').replace(/\//g, '_'))
            Object.assign(metrics, leaves)
        }
        if (previous?.metrics) {
            for (const [key, value] of Object.entries(metrics)) {
                const before = previous.metrics[key]
                if (typeof before !== 'number' || before === 0) continue
                const change = (value - before) / Math.abs(before)
                if (Math.abs(change) >= 0.2) {
                    this.memory.observe({
                        key: `trend.${result.agentId}.${result.capability}.${key}`,
                        value: { from: before, to: value, change: Number(change.toFixed(2)) },
                        tags: ['trend', result.agentId, change > 0 ? 'up' : 'down'],
                        sourceRun: result.taskId,
                        confidence: 0.65
                    })
                }
            }
        }
        if (episode) episode.metrics = metrics
        this.memory.save()

        return {
            score: episode?.score,
            capabilityScore: this.memory.capabilityScore(result.agentId, result.capability),
            proposals: this.proposals.filter((proposal) => proposal.agentId === result.agentId)
        }
    }

    /** Monthly maintenance: confidence decay + a human-facing review packet. */
    review() {
        const decay = this.memory.decay({ days: 60 })
        return {
            decay,
            proposals: this.proposals,
            generatedAt: new Date().toISOString(),
            version: config.kernel.version
        }
    }
}
