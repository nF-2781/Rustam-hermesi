#!/usr/bin/env node
/**
 * Migratsiya ishga tushiruvchi: `db/migrations/*.sql` fayllarini nom tartibida qo'llaydi.
 *
 * Ishlatish::
 *
 *     node --env-file=.env scripts/db-migrate.mjs
 *
 * Qo'llangan fayllar `schema_migrations` jadvalida qayd etiladi — takroriy yurgizish
 * xavfsiz. DROP/TRUNCATE yo'q: har fayl o'z ishini `IF NOT EXISTS` bilan boshlaydi.
 */
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { closePool, getPool } from '../digital-org/state/task_store.mjs';

const MIGRATIONS_DIR = fileURLToPath(new URL('../db/migrations/', import.meta.url));

async function main() {
  const pool = getPool();
  await pool.query(
    'CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())',
  );

  const files = (await readdir(MIGRATIONS_DIR)).filter((name) => name.endsWith('.sql')).sort();
  const { rows } = await pool.query('SELECT version FROM schema_migrations');
  const applied = new Set(rows.map((row) => row.version));

  let count = 0;
  for (const file of files) {
    if (applied.has(file)) continue;
    const sql = await readFile(path.join(MIGRATIONS_DIR, file), 'utf8');
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      await client.query(sql);
      await client.query('INSERT INTO schema_migrations (version) VALUES ($1)', [file]);
      await client.query('COMMIT');
      count += 1;
      console.log('applied ' + file);
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
  }

  console.log('migrations: ' + files.length + ' total, ' + count + ' applied now, ' + (files.length - count) + ' already applied');
}

try {
  await main();
} finally {
  await closePool();
}