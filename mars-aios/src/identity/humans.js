import { config } from '../config.js'
import { request } from '../lib/http.js'
import { permissionsForRole } from '../policy/rbac.js'

/**
 * Human principal resolution.
 *
 * A human identity is never constructed by the AIOS: it is read back from MARS
 * with that human's own token. Role, branch, mentor groups and parent children
 * all come from the backend, so a delegation can only reproduce authority the
 * backend already recognizes.
 */
export async function resolveHuman({ role, vault, baseUrl = config.apiBaseUrl, timeoutMs = config.timeoutMs }) {
    const token = await vault.tokenFor(role)

    const me = await request(`${baseUrl}/api/auth/me`, { token, timeoutMs })
    if (!me.ok) throw new Error(`Human identity olinmadi (HTTP ${me.status})`)
    const user = me.data?.user || me.data?.data?.user || {}
    const human = {
        id: String(user._id || user.id || ''),
        role: me.data?.role || role,
        branchId: user.branch ? String(user.branch._id || user.branch) : null,
        groupIds: [],
        childIds: [],
        permissions: permissionsForRole(me.data?.role || role)
    }
    if (!human.id) throw new Error('MARS /api/auth/me javobida foydalanuvchi ID yo‘q')

    if (role === 'mentor') {
        const groups = await request(`${baseUrl}/api/mentor/groups`, { token, timeoutMs })
        const rows = groups.data?.groups || groups.data?.data?.groups || []
        human.groupIds = rows.map((row) => String(row._id)).filter(Boolean)
    }

    if (role === 'parent') {
        const profile = await request(`${baseUrl}/api/parent/me`, { token, timeoutMs })
        const children = profile.data?.children || profile.data?.data?.children || []
        human.childIds = children.map((child) => String(child._id)).filter(Boolean)
        human.branchId = human.branchId || (children[0]?.branch ? String(children[0].branch._id || children[0].branch) : null)
    }

    return human
}

/** Explicit, labelled simulation used by `npm run demo` (no production data). */
export function sandboxHuman(overrides = {}) {
    const role = overrides.role || 'bm'
    return {
        id: overrides.id || `sandbox:${role}`,
        role,
        branchId: overrides.branchId ?? '64b000000000000000000001',
        groupIds: overrides.groupIds || [],
        childIds: overrides.childIds || [],
        permissions: permissionsForRole(role),
        sandbox: true
    }
}
