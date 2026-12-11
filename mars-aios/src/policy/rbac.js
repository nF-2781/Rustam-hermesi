/**
 * RBAC (Role Based Access Control).
 *
 * Roles are exactly the roles the MARS backend issues in JWTs
 * (src/middleware/auth.middleware.js -> roleConfig).
 *
 * The permission unit is an AIOS *capability*, not an endpoint and not a broad
 * domain such as "finance". That granularity is what makes delegation safe: a
 * mentor can authorize "analytics.student_performance" without silently gaining
 * "analytics.finance_health", even though one agent publishes both.
 *
 * A permission may only be granted where the backend itself grants the role the
 * matching endpoint (verified in docs/API-ENDPOINT-AUDIT.md).
 */
const ANALYTICS = [
    'analytics.branch_health',
    'analytics.finance_health',
    'analytics.debtor_health',
    'analytics.student_performance',
    'analytics.platform_status'
]

const BRANCH = [
    'branch.overview',
    'branch.capacity',
    'branch.schedule_risks',
    'branch.attendance_risks',
    'branch.retention',
    'branch.growth_funnel',
    'branch.staff',
    'branch.audit'
]

const GROWTH = ['growth.lead_funnel', 'growth.demand', 'growth.churn', 'growth.conversion_context']
const FINANCE = ['finance.overview', 'finance.debtors', 'finance.expenses', 'finance.payroll', 'finance.branch_comparison']
const MENTOR = ['mentor.dashboard', 'mentor.attendance_review', 'mentor.homework_review', 'mentor.student_profile', 'mentor.earnings', 'mentor.lesson_plan']
const PARENT = ['parent.child_summary', 'parent.child_progress', 'parent.child_schedule', 'parent.child_payments']
const TUTOR = ['tutor.directory', 'tutor.my_sessions', 'tutor.workspace']
const INTERN = ['intern.progress', 'intern.attendance', 'intern.balance']

export const ROLE_PERMISSIONS = {
    owner: ['*'],
    ceo: ['*'],
    superadmin: ['*'],
    // admin/bm: branch, growth and the branch-safe analytics endpoints
    admin: [...BRANCH, ...GROWTH, 'analytics.branch_health', 'analytics.debtor_health', 'analytics.student_performance'],
    bm: [...BRANCH, ...GROWTH, 'analytics.branch_health', 'analytics.debtor_health', 'analytics.student_performance'],
    financeManager: [...FINANCE, 'analytics.branch_health', 'analytics.finance_health', 'analytics.debtor_health'],
    bugalter: [...FINANCE, 'analytics.finance_health', 'analytics.debtor_health'],
    mentor: [...MENTOR, 'analytics.student_performance'],
    tutor: TUTOR,
    parent: PARENT,
    student: [],
    intern: INTERN,
    // Auditor is intentionally given no agent capability: the audit role reads
    // the audit log, not student/finance operational data.
    auditor: [],
    mcpAnalytics: ANALYTICS
}

export const KNOWN_ROLES = Object.keys(ROLE_PERMISSIONS)

export const ALL_PERMISSIONS = [...new Set(Object.values(ROLE_PERMISSIONS).flat().filter((permission) => permission !== '*'))]

export const expandPermissions = (permissions = []) =>
    permissions.includes('*') ? ALL_PERMISSIONS : [...new Set(permissions)]

export function permissionsForRole(role) {
    return expandPermissions(ROLE_PERMISSIONS[role] || [])
}

export function rbacCheck(role, permission) {
    const granted = ROLE_PERMISSIONS[role] || []
    const allow = granted.includes('*') || granted.includes(permission)
    return {
        allow,
        role,
        permission,
        reason: allow ? `role "${role}" grants "${permission}"` : `role "${role}" has no "${permission}"`
    }
}
