CREATE TABLE jobs (
 id uuid PRIMARY KEY, state text NOT NULL DEFAULT 'queued'
 CHECK (state IN ('queued','processing','completed','failed')),
 pdf bytea, summary text, error text,
 attempt int NOT NULL DEFAULT 0, lease timestamptz,
 created timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX jobs_pending ON jobs(created) WHERE state IN ('queued','processing');
