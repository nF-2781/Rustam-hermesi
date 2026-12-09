/**
 * Mars AI OS — State qatlami: A2A vazifalari (Prisma Postgres).
 *
 * `task_store.py` (SQLite) bilan bir xil jadval shakli, lekin yozuv/oqish yo'li
 * Postgres orqali: `db/migrations/001_a2a_tasks.sql` `tasks` jadvalini yaratadi.
 *
 * Faqat server tomonida ishlaydi (route handler, MCP server, skript) — brauzerga
 * yuborilmaydi. Ulanish satri faqat `process.env.DATABASE_URL` dan olinadi.
 *
 * Ishlatish::
 *
 *     import { createTask, getTask, listTasks } from './task_store.mjs';
 *     const task = await createTask({ event_type: 'GROUP_LAUNCH_ORDER',
 *       from_agent: 'academic-manager', to_agent: 'branch-manager' });
 *     const same = await getTask(task.task_id);
 */
import { fileURLToPath, pathToFileURL } from 'node:url';

import { Pool } from 'pg';

const PRIORITIES = new Set(['low', 'normal', 'high', 'critical']);
const POOL_KEY = Symbol.for('mars.digital-org.state.pgPool');
const DEFAULT_LIMIT = 50;

// Node o'zi .env yuklamaydi (Next.js/Nuxt emas) — shuning uchun server startda bir marta.
if (!process.env.DATABASE_URL) {
  try {
    process.loadEnvFile(fileURLToPath(new URL('../../.env', import.meta.url)));
  } catch {
    // .env yo'q: DATABASE_URL atrof-muhitdan keladi (masalan --env-file bilan).
  }
}

function pool() {
  if (!globalThis[POOL_KEY]) {
    const connectionString = process.env.DATABASE_URL;
    if (!connectionString) {
      throw new Error('DATABASE_URL yoq: .env ga yozing (claimdan keyin Prisma Console).');
    }
    globalThis[POOL_KEY] = new Pool({ connectionString, max: 4 });
  }
  return globalThis[POOL_KEY];
}

export function getPool() {
  return pool();
}

export async function closePool() {
  const current = globalThis[POOL_KEY];
  if (!current) return;
  delete globalThis[POOL_KEY];
  await current.end();
}

/** Yangi A2A vazifasini `queued` holatida yozadi (parametrli INSERT). */
export async function createTask({
  event_type,
  from_agent,
  to_agent,
  payload = {},
  priority = 'normal',
  ttl_minutes = 15,
  requires_approval = false,
  task_id = crypto.randomUUID(),
} = {}) {
  if (!String(event_type ?? '').trim()) {
    throw new Error('`event_type` majburiy (erkin matn emas, jadval kaliti).');
  }
  for (const [name, value] of [['from_agent', from_agent], ['to_agent', to_agent]]) {
    if (!String(value ?? '').trim()) throw new Error(`\`${name}\` majburiy.`);
  }
  if (!PRIORITIES.has(priority)) {
    throw new Error('`priority`: low | normal | high | critical');
  }

  const now = new Date();
  const expiresAt = new Date(now.getTime() + Math.max(1, Number(ttl_minutes)) * 60_000);
  const { rows } = await pool().query(
    `INSERT INTO tasks (task_id, event_type, from_agent, to_agent, status, priority, payload,
                        requires_approval, created_at, updated_at, expires_at)
     VALUES ($1, $2, $3, $4, 'queued', $5, $6::jsonb, $7, $8, $9, $10)
     RETURNING *`,
    [
      task_id,
      event_type,
      from_agent,
      to_agent,
      priority,
      JSON.stringify(payload ?? {}),
      Boolean(requires_approval),
      now,
      now,
      expiresAt,
    ],
  );
  return rows[0];
}

/** Bitta vazifani o'qiydi (parametrli SELECT). */
export async function getTask(task_id) {
  const { rows } = await pool().query('SELECT * FROM tasks WHERE task_id = $1', [task_id]);
  return rows[0] ?? null;
}

/** Vazifalar ro'yxati: holat yoki agent bo'yicha filtr (barcha qiymatlar parametr). */
export async function listTasks({ status, agent, limit = DEFAULT_LIMIT } = {}) {
  const clauses = [];
  const values = [];
  if (status) {
    values.push(status);
    clauses.push(`status = $${values.length}`);
  }
  if (agent) {
    values.push(agent);
    clauses.push(`(from_agent = $${values.length} OR to_agent = $${values.length})`);
  }
  const safeLimit = Math.max(1, Math.trunc(Number(limit) || DEFAULT_LIMIT));
  values.push(safeLimit);
  const where = clauses.length ? ` WHERE ${clauses.join(' AND ')}` : '';
  const { rows } = await pool().query(
    `SELECT * FROM tasks${where} ORDER BY created_at DESC LIMIT $${values.length}`,
    values,
  );
  return rows;
}

/** Holat bo'yicha hisob (diagnostika uchun, `task_store.py::counts` bilan bir xil). */
export async function countTasks() {
  const { rows } = await pool().query('SELECT status, COUNT(*)::int AS n FROM tasks GROUP BY status');
  return Object.fromEntries(rows.map((row) => [row.status, row.n]));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    console.log(JSON.stringify({ counts: await countTasks() }, null, 2));
  } finally {
    await closePool();
  }
}