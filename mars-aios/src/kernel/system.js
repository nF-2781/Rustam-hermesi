import { config } from '../config.js'
import { MarsApiClient } from '../api/marsClient.js'
import { AgentRegistry } from '../agents/registry.js'
import { IdentityKernel } from '../identity/identity.js'
import { TokenVault } from '../identity/tokenVault.js'
import { MessageBus } from './a2a.js'
import { SelfImprovement } from './improvement.js'
import { MemoryStore } from './memory.js'
import { AgentRuntime } from './runtime.js'
import { StateStore } from './state.js'

export function createSystem({ baseUrl = config.apiBaseUrl, credentials = undefined } = {}) {
    const identity = new IdentityKernel()
    const registry = new AgentRegistry({ identity })
    const api = new MarsApiClient({ baseUrl, allowlist: registry.endpointAllowlist() })
    const vault = new TokenVault({ baseUrl, ...(credentials ? { credentials } : {}) })
    const state = new StateStore()
    const memory = new MemoryStore()
    const improvement = new SelfImprovement({ memory })
    const bus = new MessageBus({ registry, identity, memory })
    const runtime = new AgentRuntime({ registry, identity, vault, state, memory, api, improvement, bus })
    return { config, identity, registry, api, vault, state, memory, improvement, bus, runtime }
}
