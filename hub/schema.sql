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

-- Who did what. Also the raw data for adoption reporting.
CREATE TABLE IF NOT EXISTS activity (
    id          serial PRIMARY KEY,
    person      text NOT NULL,
    role        text NOT NULL,
    action      text NOT NULL,
    detail      text,
    simulated   boolean NOT NULL DEFAULT false,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS activity_when ON activity (created_at);

-- Every matching decision, so a rule change can be tried on past pairs first.
CREATE TABLE IF NOT EXISTS match_log (
    run_id     int PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
    incoming   jsonb NOT NULL,
    candidate  jsonb,
    score      numeric NOT NULL,
    verdict    text NOT NULL
);

CREATE TABLE IF NOT EXISTS rule_versions (
    id            serial PRIMARY KEY,
    auto_link_at  numeric NOT NULL,
    review_at     numeric NOT NULL,
    reason        text NOT NULL,
    changed_by    text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS assessments (
    id          serial PRIMARY KEY,
    company     text NOT NULL,
    answers     jsonb NOT NULL,
    created_by  text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS poc_runs (
    id          serial PRIMARY KEY,
    status      text NOT NULL DEFAULT 'running',
    results     jsonb NOT NULL DEFAULT '[]',
    started_by  text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE TABLE IF NOT EXISTS preflight_runs (
    id          serial PRIMARY KEY,
    results     jsonb NOT NULL,
    created_by  text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS signoffs (
    item        text PRIMARY KEY,
    signed_by   text NOT NULL,
    signed_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tickets (
    id           serial PRIMARY KEY,
    run_id       int REFERENCES runs(id) ON DELETE SET NULL,
    title        text NOT NULL,
    severity     int NOT NULL CHECK (severity BETWEEN 1 AND 4),
    status       text NOT NULL DEFAULT 'open',    -- open | waiting | escalated | closed
    article      text,
    diagnostics  jsonb NOT NULL DEFAULT '{}',
    root_cause   text,
    resolution   text,
    opened_by    text NOT NULL,
    simulated    boolean NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    respond_by   timestamptz NOT NULL,
    responded_at timestamptz,
    closed_at    timestamptz
);

CREATE TABLE IF NOT EXISTS ticket_notes (
    id          serial PRIMARY KEY,
    ticket_id   int NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    kind        text NOT NULL,                    -- internal | reply | status
    body        text NOT NULL,
    author      text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
