import crypto from 'node:crypto'

/** Deterministic JSON so signatures survive key ordering changes. */
export function canonical(value) {
    if (value === null || typeof value !== 'object') return JSON.stringify(value)
    if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`
    const keys = Object.keys(value).sort()
    return `{${keys.map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(',')}}`
}

export const sha256 = (value) =>
    crypto.createHash('sha256').update(typeof value === 'string' ? value : canonical(value)).digest('hex')

export const newId = (prefix) => `${prefix}_${crypto.randomUUID()}`

export function generateKeyPair() {
    const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519')
    return {
        publicKey: publicKey.export({ type: 'spki', format: 'der' }).toString('base64'),
        privateKey: privateKey.export({ type: 'pkcs8', format: 'der' }).toString('base64')
    }
}

export function sign(payload, privateKeyB64) {
    const key = crypto.createPrivateKey({ key: Buffer.from(privateKeyB64, 'base64'), format: 'der', type: 'pkcs8' })
    return crypto.sign(null, Buffer.from(canonical(payload)), key).toString('base64')
}

export function verify(payload, signatureB64, publicKeyB64) {
    try {
        const key = crypto.createPublicKey({ key: Buffer.from(publicKeyB64, 'base64'), format: 'der', type: 'spki' })
        return crypto.verify(null, Buffer.from(canonical(payload)), key, Buffer.from(signatureB64, 'base64'))
    } catch {
        return false
    }
}
