/**
 * Minimal fetch wrapper: timeout, JSON, normalized errors.
 * The AIOS never talks to MongoDB directly — REST is the only contract.
 */
export async function request(url, { method = 'GET', token, body, timeoutMs = 15000 } = {}) {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), timeoutMs)
    try {
        const response = await fetch(url, {
            method,
            headers: {
                accept: 'application/json',
                ...(body ? { 'content-type': 'application/json' } : {}),
                ...(token ? { authorization: `Bearer ${token}` } : {})
            },
            body: body ? JSON.stringify(body) : undefined,
            signal: controller.signal
        })
        const text = await response.text()
        let data = null
        if (text) {
            try {
                data = JSON.parse(text)
            } catch {
                data = { raw: text.slice(0, 500) }
            }
        }
        return { ok: response.ok, status: response.status, data }
    } catch (error) {
        return {
            ok: false,
            status: 0,
            error: error.name === 'AbortError' ? 'timeout' : error.message
        }
    } finally {
        clearTimeout(timer)
    }
}

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
