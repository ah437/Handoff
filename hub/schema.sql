CREATE TABLE IF NOT EXISTS runs (
    id              serial PRIMARY KEY,
    business_key    text UNIQUE NOT NULL,      -- one per opportunity or per case update
    kind            text NOT NULL,             -- onboarding | case_update
    source          text NOT NULL,             -- webhook | reconcile
    crm_account_id  text,
    account_name    text,
    payload         jsonb NOT NULL,
    context         jsonb NOT NULL DEFAULT '{}',  -- results of finished steps, so a retry can resume
    status          text NOT NULL DEFAULT 'queued',
    attempts        int NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    message         text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz
);
CREATE INDEX IF NOT EXISTS runs_due ON runs (status, next_attempt_at);

CREATE TABLE IF NOT EXISTS steps (
    id          serial PRIMARY KEY,
    run_id      int NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    name        text NOT NULL,
    status      text NOT NULL,                 -- ok | error | waiting
    summary     text NOT NULL,
    calls       jsonb NOT NULL DEFAULT '[]',   -- what was sent and returned
    duration_ms int NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS links (
    crm_account_id     text PRIMARY KEY,
    billing_id         text,
    desk_account_id    text,
    last_case_update   timestamptz
);

CREATE TABLE IF NOT EXISTS reviews (
    id          serial PRIMARY KEY,
    run_id      int UNIQUE NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    incoming    jsonb NOT NULL,
    candidate   jsonb NOT NULL,
    score       numeric NOT NULL,
    reasons     jsonb NOT NULL,
    decision    text,                          -- link | create
    decided_by  text,
    decided_at  timestamptz
);
