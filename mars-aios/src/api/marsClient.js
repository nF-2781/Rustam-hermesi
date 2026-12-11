import { config } from '../config.js'
import { request } from '../lib/http.js'

/**
 * The only way an agent touches MARS. Three hard rules:
 *   1. GET only — mutation is structurally impossible.
 *   2. path must be in the manifest-derived allowlist.
 *   3. no arbitrary URL is ever accepted from a model or an A2A message.
 */
export class MarsApiClient {
    constructor({ baseUrl = config.apiBaseUrl, timeoutMs = config.timeoutMs, allowlist }) {
        this.baseUrl = baseUrl
        this.timeoutMs = timeoutMs
        this.allowlist = allowlist instanceof Set ? allowlist : new Set(allowlist || [])
        this.callCount = 0
    }

    #fill(path, pathParams = {}) {
        return path.replace(/:([A-Za-z0-9_]+)/g, (_, name) => {
            const value = pathParams[name]
            if (value === undefined || value === null || value === '') {
                throw new Error(`Majburiy path parametri yo'q: ${name}`)
            }
            return encodeURIComponent(String(value))
        })
    }

    async get(path, { query = {}, pathParams = {}, token } = {}) {
        if (!this.allowlist.has(path)) {
            throw new Error(`Endpoint allowlist'da yo'q: ${path}`)
        }
        const url = new URL(`${this.baseUrl}${this.#fill(path, pathParams)}`)
        for (const [key, value] of Object.entries(query)) {
            if (value !== undefined && value !== null && value !== '') url.searchParams.set(key, String(value))
        }
        this.callCount += 1
        return request(url.toString(), { method: 'GET', token, timeoutMs: this.timeoutMs })
    }
}
