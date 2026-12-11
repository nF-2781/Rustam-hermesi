import { config } from '../config.js'

/**
 * ABAC (Attribute Based Access Control).
 *
 * RBAC answers "which intent may this role have". ABAC answers "may this exact
 * request, with these attributes, right now". It is deny-overrides: one matched
 * deny blocks the call even if RBAC said yes.
 *
 * Attribute sources are explicit:
 *   subject     <- verified delegation (human id, role, branch, groups, children)
 *   resource    <- the concrete request target (branch/group/child endpoint)
 *   action      <- read/a2a + permission
 *   environment <- clock, agent id, purpose, A2A depth, export flags
 */

const resolve = (path, ctx) => path.split('.').reduce((value, key) => (value == null ? undefined : value[key]), ctx)

const compare = (op, actual, expected, ctx) => {
    switch (op) {
        case '$eq': return actual === expected
        case '$neq': return actual !== expected
        case '$in': return Array.isArray(expected) && expected.includes(actual)
        case '$nin': return Array.isArray(expected) && !expected.includes(actual)
        case '$exists': return expected ? actual !== undefined && actual !== null && actual !== '' : actual === undefined || actual === null || actual === ''
        case '$gt': return actual !== undefined && actual > expected
        case '$gte': return actual !== undefined && actual >= expected
        case '$lt': return actual !== undefined && actual < expected
        case '$lte': return actual !== undefined && actual <= expected
        // attribute-to-attribute comparisons
        case '$neSubject': {
            const subjectValue = resolve(`subject.${expected}`, ctx)
            if (subjectValue === undefined || subjectValue === null) return true
            return actual !== subjectValue
        }
        case '$eqSubject': return actual === resolve(`subject.${expected}`, ctx)
        case '$startsWith': return typeof actual === 'string' && actual.startsWith(expected)
        case '$notInSubject': {
            const list = resolve(`subject.${expected}`, ctx)
            if (!Array.isArray(list) || list.length === 0) return true
            return !list.map(String).includes(String(actual))
        }
        case '$inSubject': {
            const list = resolve(`subject.${expected}`, ctx)
            return Array.isArray(list) && list.map(String).includes(String(actual))
        }
        default:
            throw new Error(`Noma'lum ABAC operatori: ${op}`)
    }
}

const clauseMatches = (clause, ctx) => {
    const [path, condition] = Object.entries(clause)[0]
    const actual = resolve(path, ctx)
    if (condition !== null && typeof condition === 'object' && !Array.isArray(condition)) {
        return Object.entries(condition).every(([op, expected]) => compare(op, actual, expected, ctx))
    }
    return actual === condition
}

export const POLICY_SET = [
    {
        id: 'RO-1',
        description: "AIOS faqat o'qish (read-only) — LMSga yozuv yo'q",
        effect: 'deny',
        when: { 'action.type': { $neq: 'read' } }
    },
    {
        id: 'ID-1',
        description: 'Har bir agent chaqiruvi inson delegatsiyasiga bog‘langan bo‘lishi shart',
        effect: 'deny',
        when: { 'subject.delegationId': { $exists: false } }
    },
    {
        id: 'ID-2',
        description: 'Muddati o‘tgan delegatsiya bilan ishlash taqiqlanadi',
        effect: 'deny',
        when: {
            'subject.delegationExpiresAt': { $lte: '${environment.now}' }
        }
    },
    {
        id: 'ID-3',
        description: 'Boshqa agent pasporti bilan chaqiruv qilish taqiqlanadi',
        effect: 'deny',
        when: { 'environment.agentId': { $neq: '${subject.agentId}' } }
    },
    {
        id: 'BR-1',
        description: 'Filial izolyatsiyasi: boshqa filial ma’lumotiga kirish yo‘q',
        effect: 'deny',
        when: {
            'resource.branchId': { $exists: true, $neSubject: 'branchId' },
            'subject.role': { $nin: ['owner', 'ceo', 'superadmin'] }
        }
    },
    {
        id: 'GR-1',
        description: 'Mentor faqat o‘ziga biriktirilgan guruhlarni ko‘radi',
        effect: 'deny',
        when: {
            'subject.role': { $eq: 'mentor' },
            'resource.groupId': { $exists: true },
            'resource.groupId': { $notInSubject: 'groupIds' }
        }
    },
    {
        id: 'PA-1',
        description: 'Ota-ona faqat o‘z farzandi ma’lumotini ko‘radi',
        effect: 'deny',
        when: {
            'subject.role': { $eq: 'parent' },
            'resource.childId': { $exists: true },
            'resource.childId': { $notInSubject: 'childIds' }
        }
    },
    {
        id: 'PII-1',
        description: 'Shaxsiy ma’lumotlarni ochiq (raw) rejimda chiqarish taqiqlanadi',
        effect: 'deny',
        when: { 'environment.includePersonalData': { $eq: true } }
    },
    {
        id: 'FI-1',
        description: 'Moliya ma’lumotlari faqat e’lon qilingan maqsad bilan olinadi',
        effect: 'deny',
        when: {
            'action.permission': { $startsWith: 'finance.' },
            'environment.purpose': { $nin: ['finance_analysis', 'reconciliation', 'reporting', 'operations'] }
        }
    },
    {
        id: 'TIME-1',
        description: 'Ish vaqtidan tashqari avtomatik chaqiruvlar bloklanadi (owner/CEO mustasno)',
        effect: 'deny',
        when: {
            'subject.role': { $nin: ['owner', 'ceo', 'superadmin'] },
            'environment.hour': { $lt: config.businessHours.from }
        }
    },
    {
        id: 'TIME-2',
        description: 'Ish vaqtidan tashqari avtomatik chaqiruvlar bloklanadi (owner/CEO mustasno)',
        effect: 'deny',
        when: {
            'subject.role': { $nin: ['owner', 'ceo', 'superadmin'] },
            'environment.hour': { $gt: config.businessHours.to }
        }
    },
    {
        id: 'A2A-1',
        description: 'Agentlararo zanjir chuqurligi cheklangan (loop himoyasi)',
        effect: 'deny',
        when: {
            'action.type': { $eq: 'a2a' },
            'environment.a2aDepth': { $gt: config.a2aMaxDepth }
        }
    }
]

/**
 * Two-pass evaluation:
 *   1. expand ${environment.*} placeholders so policies stay declarative
 *   2. AND all clauses, apply effect
 */
export function evaluateAbac(context, policies = POLICY_SET) {
    const ctx = {
        ...context,
        subject: { ...(context.subject || {}) },
        resource: { ...(context.resource || {}) },
        action: { ...(context.action || {}) },
        environment: { ...(context.environment || {}) }
    }
    // attribute-to-attribute comparisons need the resolved values on both sides
    ctx.environment.now = ctx.environment.now || new Date().toISOString()

    const matched = []
    for (const policy of policies) {
        const clauses = Object.entries(policy.when).map(([path, condition]) => {
            if (condition && typeof condition === 'object' && !Array.isArray(condition)) {
                const expanded = Object.fromEntries(Object.entries(condition).map(([op, expected]) => {
                    if (typeof expected === 'string' && expected.startsWith('${') && expected.endsWith('}')) {
                        return [op, resolve(expected.slice(2, -1), ctx)]
                    }
                    return [op, expected]
                }))
                return { [path]: expanded }
            }
            return { [path]: condition }
        })
        if (clauses.every((clause) => clauseMatches(clause, ctx))) {
            matched.push({ id: policy.id, description: policy.description, effect: policy.effect })
        }
    }
    const denied = matched.filter((policy) => policy.effect === 'deny')
    return {
        allow: denied.length === 0,
        matched,
        denials: denied,
        reason: denied.length === 0
            ? 'hech qanday deny siyosati mos kelmadi'
            : denied.map((policy) => `${policy.id}: ${policy.description}`).join(' | ')
    }
}
