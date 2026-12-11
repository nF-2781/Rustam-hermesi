import fs from 'node:fs'
import path from 'node:path'
import { dataPath } from '../config.js'
import { newId } from '../lib/crypto.js'

/**
 * State layer — explicit finite state machine with an append-only journal.
 *
 * Why a state machine instead of a promise chain: an agent run can be paused by
 * a missing delegation, resumed after a token refresh, or escalated to a human.
 * Every transition is validated and journaled, so the system can answer "what
 * happened, in which order, with which authority".
 */
export const TRANSITIONS = {
    created: ['authorized', 'denied', 'failed'],
    authorized: ['planned', 'denied', 'failed'],
    planned: ['executing', 'failed', 'escalated'],
    executing: ['validating', 'failed', 'escalated'],
    validating: ['completed', 'failed', 'escalated', 'denied'],
    completed: [],
    denied: [],
    failed: ['created'],
    escalated: ['created', 'completed']
}

const TERMINAL = new Set(['completed', 'denied', 'failed'])

export class StateStore {
    constructor({ file = dataPath('tasks.json'), journal = dataPath('journal.ndjson') } = {}) {
        this.file = file
        this.journalFile = journal
        this.tasks = new Map()
        this.#load()
        fs.mkdirSync(path.dirname(this.file), { recursive: true })
    }

    #load() {
        try {
            const raw = JSON.parse(fs.readFileSync(this.file, 'utf8'))
            for (const task of raw) this.tasks.set(task.id, task)
        } catch {
            // first run
        }
    }

    #persist() {
        fs.writeFileSync(this.file, JSON.stringify([...this.tasks.values()].slice(-200), null, 2))
    }

    #journal(event) {
        fs.appendFileSync(this.journalFile, `${JSON.stringify(event)}\n`)
    }

    create({ agentId, capability, intent, parentTaskId = null, attributes = {} }) {
        const task = {
            id: newId('task'),
            agentId,
            capability,
            intent: intent || null,
            parentTaskId,
            status: 'created',
            attributes,
            steps: [],
            denials: [],
            citations: [],
            result: null,
            error: null,
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString()
        }
        this.tasks.set(task.id, task)
        this.#journal({ at: task.createdAt, taskId: task.id, event: 'created', agentId, capability })
        this.#persist()
        return task
    }

    transition(task, next, meta = {}) {
        const allowed = TRANSITIONS[task.status] || []
        if (!allowed.includes(next)) {
            throw new Error(`Noto'g'ri holat o'tishi: ${task.status} -> ${next} (${task.id})`)
        }
        const from = task.status
        task.status = next
        task.updatedAt = new Date().toISOString()
        if (meta.reason) task.error = meta.reason
        this.#journal({ at: task.updatedAt, taskId: task.id, event: 'transition', from, to: next, ...meta })
        this.#persist()
        return task
    }

    step(task, step) {
        const entry = { at: new Date().toISOString(), ...step }
        task.steps.push(entry)
        task.updatedAt = entry.at
        this.#journal({ taskId: task.id, event: 'step', ...entry })
        this.#persist()
        return entry
    }

    deny(task, denial) {
        task.denials.push({ at: new Date().toISOString(), ...denial })
        this.#journal({ taskId: task.id, event: 'deny', ...denial })
        this.#persist()
    }

    complete(task, result) {
        task.result = result
        task.updatedAt = new Date().toISOString()
        this.#journal({ taskId: task.id, event: 'result', status: result?.status })
        this.#persist()
        return task
    }

    fail(task, reason) {
        task.error = reason
        if (task.status !== 'failed') {
            task.status = 'failed'
            task.updatedAt = new Date().toISOString()
            this.#journal({ taskId: task.id, event: 'failed', reason })
        }
        this.#persist()
        return task
    }

    get(id) {
        return this.tasks.get(id) || null
    }

    pending() {
        return [...this.tasks.values()].filter((task) => !TERMINAL.has(task.status))
    }

    /** Resume after a crash/approval: reopens a terminal task under a new attempt. */
    resume(id) {
        const task = this.get(id)
        if (!task) throw new Error(`Task topilmadi: ${id}`)
        task.status = 'created'
        task.error = null
        task.updatedAt = new Date().toISOString()
        this.#journal({ taskId: id, event: 'resumed' })
        this.#persist()
        return task
    }

    summary() {
        const counts = {}
        for (const task of this.tasks.values()) counts[task.status] = (counts[task.status] || 0) + 1
        return { total: this.tasks.size, counts, pending: this.pending().length }
    }
}
