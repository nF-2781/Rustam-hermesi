import assert from 'node:assert/strict'
import os from 'node:os'
import path from 'node:path'
import test from 'node:test'

process.env.AIOS_DATA_DIR = path.join(os.tmpdir(), `mars-aios-test-${process.pid}`)

const { createSystem } = await import('../src/kernel/system.js')
const { sandboxHuman } = await import('../src/identity/humans.js')
const { evaluateAbac } = await import('../src/policy/abac.js')
const { rbacCheck, permissionsForRole } = await import('../src/policy/rbac.js')
const { redact } = await import('../src/policy/pii.js')

const system = createSystem()
const branchA = '64b000000000000000000001'
const branchB = '64b000000000000000000002'

const delegationFor = (agentId, human) => system.identity.issueDelegation({
    manifest: system.registry.get(agentId),
    human,
    purpose: 'operations'
})

test('passport binds the agent to its exact capability surface', () => {
    const manifest = system.registry.get('campus')
    const passport = system.registry.passport('campus')
    assert.equal(system.identity.verifyPassport(passport, manifest).valid, true)

    const tampered = JSON.parse(JSON.stringify(manifest))
    tampered.capabilities[0].endpoints.push({ method: 'GET', path: '/api/finance/overview', query: [], permission: 'branch.overview' })
    const check = system.identity.verifyPassport(passport, tampered)
    assert.equal(check.valid, false)
    assert.match(check.reason, /capability drift/)
})

test('delegation is attenuated to the target manifest for A2A', () => {
    const owner = sandboxHuman({ role: 'owner', branchId: branchA })
    const parent = delegationFor('signal', owner)
    const derived = system.identity.deriveDelegation(parent, system.registry.get('campus'))
    assert.ok(derived)
    assert.equal(derived.agentId, 'campus')
    assert.equal(derived.subject.humanId, owner.id)
    for (const permission of derived.permissions) {
        assert.ok(system.registry.get('campus').permissions.includes(permission))
    }
    const guardianGrant = system.identity.deriveDelegation(parent, system.registry.get('guardian'))
    assert.equal(guardianGrant.agentId, 'guardian')
    assert.deepEqual(guardianGrant.permissions.sort(), [...system.registry.get('guardian').permissions].sort())
    assert.ok(!guardianGrant.permissions.includes('branch.retention'))
})

test('RBAC keeps finance out of mentor capability set', () => {
    assert.equal(rbacCheck('mentor', 'analytics.finance_health').allow, false)
    assert.equal(rbacCheck('mentor', 'analytics.student_performance').allow, true)
    assert.equal(rbacCheck('mcpAnalytics', 'analytics.finance_health').allow, true)
    assert.equal(rbacCheck('parent', 'branch.retention').allow, false)
    assert.ok(permissionsForRole('owner').length > 0)
})

test('ABAC denies cross-branch, foreign child, write and expired delegation', () => {
    const future = new Date(Date.now() + 3600_000).toISOString()
    const base = (role, resource, environment = {}, actionType = 'read') => evaluateAbac({
        subject: {
            humanId: 'h1',
            role,
            branchId: branchA,
            groupIds: ['g1'],
            childIds: ['c1'],
            agentId: 'sim',
            delegationId: 'dlg',
            delegationExpiresAt: future,
            permissions: permissionsForRole(role)
        },
        resource,
        action: { type: actionType, permission: 'branch.overview' },
        environment: { now: new Date().toISOString(), hour: 10, agentId: 'sim', purpose: 'operations', a2aDepth: 0, includePersonalData: false, ...environment }
    })

    assert.equal(base('bm', { branchId: branchA }).allow, true)
    const cross = base('bm', { branchId: branchB })
    assert.equal(cross.allow, false)
    assert.equal(cross.denials[0].id, 'BR-1')
    assert.equal(base('mentor', { branchId: branchA, groupId: 'g2' }).allow, false)
    assert.equal(base('parent', { branchId: branchA, childId: 'c2' }).allow, false)
    assert.equal(base('bm', { branchId: branchA }, { includePersonalData: true }).allow, false)
    assert.equal(base('bm', { branchId: branchA }, {}, 'write').allow, false)
    assert.equal(base('bm', { branchId: branchA }, { hour: 23 }).allow, false)

    const expired = evaluateAbac({
        subject: {
            humanId: 'h1', role: 'bm', branchId: branchA, groupIds: [], childIds: [],
            agentId: 'sim', delegationId: 'dlg',
            delegationExpiresAt: new Date(Date.now() - 60_000).toISOString(),
            permissions: permissionsForRole('bm')
        },
        resource: { branchId: branchA },
        action: { type: 'read', permission: 'branch.overview' },
        environment: { now: new Date().toISOString(), hour: 10, agentId: 'sim', purpose: 'operations', a2aDepth: 0, includePersonalData: false }
    })
    assert.equal(expired.allow, false)
    assert.equal(expired.denials[0].id, 'ID-2')
})

test('state machine rejects invalid transitions and journals a run', () => {
    const task = system.state.create({ agentId: 'campus', capability: 'branch.overview', intent: 'test' })
    assert.throws(() => system.state.transition(task, 'completed'), /Noto'g'ri holat/)
    system.state.transition(task, 'authorized')
    system.state.transition(task, 'planned')
    system.state.step(task, { stage: 'plan', endpoints: ['/api/branch/overview'] })
    assert.equal(system.state.get(task.id).steps.length, 1)
    assert.ok(system.state.summary().total >= 1)
})

test('memory promotes a fact only after two consistent observations', () => {
    const key = `test.fact.${Date.now()}`
    const first = system.memory.observe({ key, value: 42, tags: ['test'], sourceRun: 'r1' })
    assert.equal(first.promoted, false)
    const second = system.memory.observe({ key, value: 42, tags: ['test'], sourceRun: 'r2' })
    assert.equal(second.promoted, true)
    assert.equal(second.fact.observations, 2)
    const confidenceBeforeConflict = second.fact.confidence
    const third = system.memory.observe({ key, value: 7, tags: ['test'], sourceRun: 'r3' })
    assert.equal(third.fact.conflicts, 1)
    assert.ok(third.fact.confidence < confidenceBeforeConflict)
    assert.ok(system.memory.recall('test fact').length >= 1)
})

test('runtime dry-run authorizes own branch and denies another branch', async () => {
    const bm = sandboxHuman({ role: 'bm', branchId: branchA })
    const delegation = delegationFor('campus', bm)

    const allowed = await system.runtime.invoke({
        agentId: 'campus',
        capabilityId: 'branch.overview',
        input: { branchId: branchA },
        delegation,
        dryRun: true
    })
    assert.equal(allowed.status, 'completed')
    assert.equal(allowed.plan.every((step) => step.rbac && step.abac), true)

    const denied = await system.runtime.invoke({
        agentId: 'campus',
        capabilityId: 'branch.overview',
        input: { branchId: branchB },
        delegation,
        dryRun: true
    })
    assert.equal(denied.status, 'denied')
    assert.ok(denied.denials.length > 0)
})

test('A2A refuses undeclared calls and routes declared ones by capability', async () => {
    const owner = sandboxHuman({ role: 'owner', branchId: branchA })
    const grant = delegationFor('signal', owner)

    const routed = await system.bus.ask({
        fromAgent: 'signal',
        capability: 'branch.retention',
        input: { branchId: branchA },
        delegation: grant,
        dryRun: true
    })
    assert.equal(routed.routedTo, 'campus')
    assert.equal(routed.result.status, 'completed')

    const blocked = await system.bus.ask({
        fromAgent: 'guardian',
        capability: 'branch.retention',
        input: { branchId: branchA },
        delegation: grant,
        dryRun: true
    })
    assert.equal(blocked.type, 'blocked')
    assert.match(blocked.reason, /manifest/)
})

test('PII redaction masks personal fields but keeps the record id', () => {
    const stats = { masked: 0 }
    const output = redact({
        _id: 'abc123',
        fullname: 'Ali Valiyev',
        phone: '+998901234567',
        nested: [{ email: 'ali@example.com', amount: 100 }]
    }, { stats })
    assert.equal(output._id, 'abc123')
    assert.equal(output.fullname, 'A***v')
    assert.equal(output.phone, '***67')
    assert.equal(output.nested[0].email, '***@***')
    assert.equal(output.nested[0].amount, 100)
    assert.equal(stats.masked, 3)
})

test('API client refuses endpoints outside the manifest allowlist', async () => {
    await assert.rejects(() => system.api.get('/api/not-declared/anything'), /allowlist/)
    await assert.rejects(() => system.api.get('/api/branch/students/../../admin'), /allowlist/)
})
