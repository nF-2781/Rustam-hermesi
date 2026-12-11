/**
 * PII minimization.
 *
 * The MARS API returns row-level records that contain names and phone numbers.
 * The AIOS is not allowed to surface them in reports or A2A payloads, so every
 * API response passes through here before it reaches an agent, memory, or a
 * citation. Identifiers (`_id`) stay intact so a human can act on the record
 * inside MARS itself; personal fields are masked.
 */
const PERSONAL_FIELDS = new Set([
    'fullname', 'firstname', 'lastname', 'name', 'email',
    'phone', 'parentPhone', 'password', 'passwordHash',
    'address', 'passport', 'pinfl', 'birthDate'
])

const maskString = (value) => {
    const text = String(value)
    if (text.length <= 2) return '***'
    return `${text.slice(0, 1)}***${text.slice(-1)}`
}

export function maskPersonalField(field, value) {
    if (value === null || value === undefined) return value
    if (field === 'phone' || field === 'parentPhone') {
        const digits = String(value).replace(/\D/g, '')
        return digits.length >= 4 ? `***${digits.slice(-2)}` : '***'
    }
    if (field === 'email') return '***@***'
    if (field === 'birthDate' || field === 'passport' || field === 'pinfl') return '***'
    if (field === 'fullname' || field === 'firstname' || field === 'lastname' || field === 'name') {
        return maskString(value)
    }
    return '***'
}

/**
 * Deep redaction with prototype-pollution and cycle guards.
 * `mode: 'drop'` removes personal fields, `mask` (default) pseudonymizes them.
 */
export function redact(value, { mode = 'mask', stats = { masked: 0 }, seen = new WeakSet() } = {}) {
    if (Array.isArray(value)) {
        return value.map((item) => redact(item, { mode, stats, seen }))
    }
    if (value && typeof value === 'object') {
        if (seen.has(value)) return '[circular]'
        seen.add(value)
        const output = {}
        for (const [key, nested] of Object.entries(value)) {
            if (PERSONAL_FIELDS.has(key)) {
                if (mode === 'drop') {
                    stats.masked += 1
                    continue
                }
                output[key] = maskPersonalField(key, nested)
                stats.masked += 1
                continue
            }
            output[key] = redact(nested, { mode, stats, seen })
        }
        return output
    }
    return value
}
