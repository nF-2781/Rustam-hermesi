import fs from 'node:fs'
import path from 'node:path'
import { dataPath } from '../config.js'
import { newId } from '../lib/crypto.js'

/**
 * Memory layer — three explicit stores instead of one blob:
 *
 *   working  : current run scratchpad, TTL-bound, never persisted to reports
 *   episodic : what happened (task, endpoints, latency, outcome score)
 *   semantic : what the organization learned (fact, confidence, evidence)
 *
 * Promotion rule: a semantic fact is created only after the same observation is
 * seen on two independent runs. One lucky number is not organizational memory.
 */
const tokenize = (text) => String(text || '')
    .toLowerCase()
    .split(/[^a-z0-9а-яёʻ'’]+/i)
    .filter((token) => token.length > 2)

export class MemoryStore {
    constructor({ file = dataPath('memory.json') } = {}) {
        this.file = file
        this.working = new Map()
        this.episodes = []
        this.semantics = []
        this.capabilityScores = {}
        this.#load()
    }

    #load() {
        try {
            const raw = JSON.parse(fs.readFileSync(this.file, 'utf8'))
            this.episodes = raw.episodes || []
            this.semantics = raw.semantics || []
            this.capabilityScores = raw.capabilityScores || {}
        } catch {
            // first run
        }
    }

    save() {
        fs.mkdirSync(path.dirname(this.file), { recursive: true })
        fs.writeFileSync(this.file, JSON.stringify({
            episodes: this.episodes.slice(-200),
            semantics: this.semantics,
            capabilityScores: this.capabilityScores
        }, null, 2))
    }

    // ---- working memory -----------------------------------------------------
    putWorking(runId, key, value) {
        const run = this.working.get(runId) || {}
        run[key] = { value, at: Date.now() }
        this.working.set(runId, run)
    }

    getWorking(runId, key) {
        return this.working.get(runId)?.[key]?.value
    }

    clearWorking(runId) {
        this.working.delete(runId)
    }

    // ---- episodic memory ----------------------------------------------------
    recordEpisode(episode) {
        const entry = {
            id: newId('ep'),
            at: new Date().toISOString(),
            ...episode
        }
        this.episodes.push(entry)
        this.episodes = this.episodes.slice(-200)
        this.#updateCapabilityScore(entry)
        this.save()
        return entry
    }

    #updateCapabilityScore(episode) {
        const key = `${episode.agentId}::${episode.capability}`
        if (typeof episode.score !== 'number') return
        const previous = this.capabilityScores[key]?.score
        const score = previous === undefined ? episode.score : previous * 0.7 + episode.score * 0.3
        this.capabilityScores[key] = {
            agentId: episode.agentId,
            capability: episode.capability,
            score: Number(score.toFixed(3)),
            samples: (this.capabilityScores[key]?.samples || 0) + 1,
            updatedAt: new Date().toISOString()
        }
    }

    capabilityScore(agentId, capability) {
        return this.capabilityScores[`${agentId}::${capability}`]?.score ?? 0.5
    }

    // ---- semantic memory ----------------------------------------------------
    observe({ key, value, tags = [], sourceRun, confidence = 0.6 }) {
        const existing = this.semantics.find((item) => item.key === key)
        if (!existing) {
            const fact = {
                id: newId('sem'),
                key,
                value,
                tags,
                confidence,
                observations: 1,
                sources: sourceRun ? [sourceRun] : [],
                conflicts: 0,
                createdAt: new Date().toISOString(),
                updatedAt: new Date().toISOString()
            }
            this.semantics.push(fact)
            this.save()
            return { fact, promoted: false }
        }
        const same = JSON.stringify(existing.value) === JSON.stringify(value)
        if (same) {
            existing.observations += 1
            existing.confidence = Math.min(1, 0.5 + existing.observations * 0.1)
            if (sourceRun && !existing.sources.includes(sourceRun)) existing.sources.push(sourceRun)
        } else {
            existing.conflicts += 1
            existing.confidence = Math.max(0.1, existing.confidence - 0.2)
        }
        existing.tags = [...new Set([...existing.tags, ...tags])]
        existing.updatedAt = new Date().toISOString()
        this.save()
        return { fact: existing, promoted: same && existing.observations >= 2 }
    }

    recall(query, { tags = [], limit = 5 } = {}) {
        const queryTokens = new Set(tokenize(query))
        const now = Date.now()
        const scored = this.semantics.map((fact) => {
            const factTokens = new Set(tokenize(`${fact.key} ${JSON.stringify(fact.value)} ${fact.tags.join(' ')}`))
            let overlap = 0
            for (const token of queryTokens) if (factTokens.has(token)) overlap += 1
            const tagScore = tags.length ? tags.filter((tag) => fact.tags.includes(tag)).length / tags.length : 0
            const ageDays = (now - new Date(fact.updatedAt).getTime()) / 86_400_000
            const recency = 1 / (1 + ageDays / 30)
            const score = (overlap * 0.5) + (tagScore * 0.3) + (fact.confidence * 0.1) + (recency * 0.1)
            return { ...fact, score: Number(score.toFixed(3)) }
        })
        return scored
            .filter((fact) => fact.score > 0)
            .sort((a, b) => b.score - a.score)
            .slice(0, limit)
    }

    /** Confidence decay + cleanup; called by the monthly self-improvement pass. */
    decay({ days = 60 } = {}) {
        const cutoff = Date.now() - days * 86_400_000
        this.semantics = this.semantics.filter((fact) => {
            if (new Date(fact.updatedAt).getTime() < cutoff) fact.confidence -= 0.15
            return fact.confidence > 0.15
        })
        this.save()
        return { remaining: this.semantics.length }
    }

    stats() {
        return {
            episodes: this.episodes.length,
            semanticFacts: this.semantics.length,
            highConfidence: this.semantics.filter((fact) => fact.confidence >= 0.8).length,
            capabilitiesTracked: Object.keys(this.capabilityScores).length
        }
    }
}
