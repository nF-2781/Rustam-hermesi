import fs from 'node:fs'
import path from 'node:path'

/**
 * Static view of the real express routers. This is the first half of the
 * "no invented endpoint" proof: every path an agent declares must exist as a
 * handler in mars-backend/src/router before the live probe even runs.
 */
export const MOUNT_PREFIXES = {
    'admin.router.js': ['/admins'],
    'aiAnalytics.router.js': ['/api/ai/analytics'],
    'assistant.router.js': ['/api/assistant'],
    'attendance.router.js': ['/attendance'],
    'auth.router.js': ['/api/auth'],
    'branch.router.js': ['/api/branches', '/api/finance/branches', '/branches'],
    'branchAdmin.router.js': ['/api/branch'],
    'branchAdminExtra.router.js': ['/api/branch'],
    'branchAdminParent.router.js': ['/api/branch'],
    'branchAdminStaff.router.js': ['/api/branch'],
    'branchAttendance.router.js': ['/api/branch'],
    'finance.router.js': ['/api/finance', '/finance'],
    'financeOwner.router.js': ['/api/finance/owner'],
    'group.router.js': ['/groups'],
    'health.router.js': ['/api/health'],
    'homework.router.js': ['/homework'],
    'intern.router.js': ['/api/intern'],
    'internSpace.router.js': ['/api/intern/space'],
    'mentor.router.js': ['/mentors'],
    'mentorPortal.router.js': ['/api/mentor'],
    'parent.router.js': ['/api/parent'],
    'parents.router.js': ['/parents'],
    'student.router.js': ['/students'],
    'studentApi.router.js': ['/api'],
    'studentPortal.router.js': ['/api/student-portal'],
    'studentSelf.router.js': ['/api/students/me', '/students/me'],
    'studentSpace.router.js': ['/api/students/me/space'],
    'tutorBooking.router.js': ['/api/tutor-bookings'],
    'workspace.router.js': ['/api/workspace']
}

const join = (prefix, routePath) => {
    if (routePath === '/') return prefix
    return `${prefix}${routePath.startsWith('/') ? '' : '/'}${routePath}`
}

export function extractSurface(routerDir) {
    const routes = []
    const files = fs.readdirSync(routerDir).filter((name) => name.endsWith('.router.js'))
    for (const file of files) {
        const source = fs.readFileSync(path.join(routerDir, file), 'utf8')
        const prefixes = MOUNT_PREFIXES[file] || []
        const pattern = /router\.(get|post|put|patch|delete)\(\s*['"]([^'"]+)['"]/g
        let match
        while ((match = pattern.exec(source)) !== null) {
            const method = match[1].toUpperCase()
            const routePath = match[2]
            for (const prefix of prefixes) {
                routes.push({ method, path: join(prefix, routePath), router: file })
            }
        }
    }
    return {
        generatedAt: new Date().toISOString(),
        source: 'mars-backend/src/router/*.router.js',
        routeCount: routes.length,
        routes
    }
}

/** Parameter names are client-side details; only position matters for matching. */
export const normalize = (routePath) => routePath.replace(/:([A-Za-z0-9_]+)/g, ':param')
