import fs from 'node:fs'
import path from 'node:path'
import { config, dataPath, loadCredentials } from '../config.js'
import { request } from '../lib/http.js'

/**
 * Each agent acts with its own MARS role/service account. Tokens are cached in
 * memory only (plus an optional gitignored cache file) and are never logged,
 * never returned in an agent response, and never placed in a report.
 */
export class TokenVault {
    constructor({ baseUrl = config.apiBaseUrl, timeoutMs = config.timeoutMs, credentials = loadCredentials() } = {}) {
        this.baseUrl = baseUrl
        this.timeoutMs = timeoutMs
        this.credentials = credentials
        this.cache = new Map()
        this.cacheFile = dataPath('tokens.json')
    }

    has(role) {
        return Boolean(this.credentials[role])
    }

    roles() {
        return Object.keys(this.credentials)
    }

    async #login(role) {
        const credential = this.credentials[role]
        if (!credential) {
            throw new Error(`"${role}" roli uchun credential yo'q (AIOS_CREDENTIALS yoki .aios/credentials.json)`)
        }
        if (credential.token) {
            return { token: credential.token, refreshToken: credential.refreshToken || null, role }
        }
        const identifier = credential.identifier || credential.phone || credential.email || credential.name
        if (!identifier || !credential.password) {
            throw new Error(`"${role}" credential identifier/password to'liq emas`)
        }
        const response = await request(`${this.baseUrl}/api/auth/login`, {
            method: 'POST',
            timeoutMs: this.timeoutMs,
            body: { identifier, password: credential.password, role }
        })
        if (!response.ok) {
            throw new Error(`MARS login "${role}" uchun muvaffaqiyatsiz (HTTP ${response.status})`)
        }
        const data = response.data || {}
        const token = data.token || data.accessToken || data?.data?.token
        const refreshToken = data.refreshToken || data?.data?.refreshToken || null
        if (!token) throw new Error('MARS login javobida token topilmadi')
        return { token, refreshToken, role }
    }

    async tokenFor(role) {
        const cached = this.cache.get(role)
        if (cached?.token) return cached.token
        const session = await this.#login(role)
        this.cache.set(role, session)
        this.#persist()
        return session.token
    }

    async refresh(role) {
        const cached = this.cache.get(role)
        if (!cached?.refreshToken) {
            this.cache.delete(role)
            return this.tokenFor(role)
        }
        const response = await request(`${this.baseUrl}/api/auth/refresh`, {
            method: 'POST',
            timeoutMs: this.timeoutMs,
            body: { refreshToken: cached.refreshToken }
        })
        if (!response.ok) {
            this.cache.delete(role)
            return this.tokenFor(role)
        }
        const data = response.data || {}
        const token = data.token || data.accessToken || data?.data?.token
        const refreshToken = data.refreshToken || data?.data?.refreshToken || cached.refreshToken
        if (!token) throw new Error('MARS refresh javobida token topilmadi')
        this.cache.set(role, { token, refreshToken, role })
        this.#persist()
        return token
    }

    #persist() {
        try {
            const plain = Object.fromEntries([...this.cache.entries()].map(([role, session]) => [role, {
                token: session.token,
                refreshToken: session.refreshToken
            }]))
            fs.mkdirSync(path.dirname(this.cacheFile), { recursive: true })
            fs.writeFileSync(this.cacheFile, JSON.stringify(plain, null, 2), { mode: 0o600 })
        } catch {
            // token cache is an optimization; failure must never break a run
        }
    }
}
