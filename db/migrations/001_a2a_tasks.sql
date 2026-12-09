-- State qatlami — A2A vazifalari (digital-org/state/task_store.mjs).
-- `task_store.py` (SQLite) jadvalining Postgres shakli; faqat CREATE, DROP yo'q.
CREATE TABLE IF NOT EXISTS tasks (
    task_id           text PRIMARY KEY,
    event_type        text NOT NULL,
    from_agent        text NOT NULL,
    to_agent          text NOT NULL,
    status            text NOT NULL DEFAULT 'queued',
    priority          text NOT NULL DEFAULT 'normal',
    payload           jsonb NOT NULL DEFAULT '{}'::jsonb,
    requires_approval boolean NOT NULL DEFAULT false,
    approval_by       text,
    attempts          integer NOT NULL DEFAULT 0,
    last_error        text,
    created_at        timestamptz NOT NULL,
    updated_at        timestamptz NOT NULL,
    expires_at        timestamptz
);

CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks (status);
CREATE INDEX IF NOT EXISTS idx_tasks_agents ON tasks (from_agent, to_agent);