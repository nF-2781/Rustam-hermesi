import fs from 'node:fs'
import path from 'node:path'

const ROOT = path.resolve(import.meta.dirname, '..')
const DATA_DIR = process.env.AIOS_DATA_DIR
    ? path.resolve(process.env.AIOS_DATA_DIR)
    : path.join(ROOT, '.aios')

const parseJson = (value, fallback) => {
    if (!value) return fallback
    try {
        return JSON.parse(value)
    } catch {
        return fallback
    }
}

const readJsonFile = (file, fallback) => {
    try {
        return JSON.parse(fs.readFileSync(file, 'utf8'))
    } catch {
        return fallback
    }
}

/**
 * Credentials are NEVER committed. Two sources are supported:
 *   1. AIOS_CREDENTIALS env: {"bm":{"identifier":"...","password":"..."}}
 *   2. .aios/credentials.json (gitignored)
 * A role entry may also carry a pre-issued {"token": "..."} (service account).
 */
export function loadCredentials() {
    const fromEnv = parseJson(process.env.AIOS_CREDENTIALS, {})
    const fromFile = readJsonFile(path.join(DATA_DIR, 'credentials.json'), {})
    return { ...fromFile, ...fromEnv }
}

export const config = {
    root: ROOT,
    dataDir: DATA_DIR,
    apiBaseUrl: (process.env.MARS_API_URL || 'https://mars-backend-six.vercel.app').replace(/\/+$/, ''),
    timeoutMs: Number(process.env.MARS_API_TIMEOUT_MS || 15000),
    requestDelayMs: Number(process.env.AIOS_REQUEST_DELAY_MS || 60),
    maxRetries: 1,
    a2aMaxDepth: Number(process.env.AIOS_A2A_MAX_DEPTH || 3),
    passportTtlHours: Number(process.env.AIOS_PASSPORT_TTL_HOURS || 720),
    delegationTtlSeconds: Number(process.env.AIOS_DELEGATION_TTL_SECONDS || 3600),
    piiMode: process.env.AIOS_PII_MODE || 'mask',
    businessHours: { from: 6, to: 22 },
    kernel: {
        name: 'MARS AIOS Kernel',
        version: '1.0.0',
        issuer: 'did:mars:kernel'
    }
}

export function ensureDataDir() {
    fs.mkdirSync(config.dataDir, { recursive: true })
    fs.mkdirSync(path.join(config.dataDir, 'keys'), { recursive: true })
    return config.dataDir
}

export function dataPath(...parts) {
    return path.join(config.dataDir, ...parts)
}
