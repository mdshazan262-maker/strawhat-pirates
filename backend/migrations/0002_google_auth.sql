-- Google sign-in + "Continue with Google" password setup.

ALTER TABLE admin_users ADD COLUMN google_sub TEXT;
ALTER TABLE admin_users ADD COLUMN password_set INTEGER NOT NULL DEFAULT 1 CHECK (password_set IN (0, 1));
ALTER TABLE admin_users ADD COLUMN avatar_url TEXT NOT NULL DEFAULT '';

CREATE UNIQUE INDEX IF NOT EXISTS idx_admin_users_google_sub
    ON admin_users(google_sub) WHERE google_sub IS NOT NULL;

CREATE TABLE IF NOT EXISTS google_auth_states (
    state TEXT PRIMARY KEY,
    next_path TEXT NOT NULL DEFAULT '/admin',
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS google_auth_tickets (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
    ticket_hash TEXT NOT NULL UNIQUE,
    purpose TEXT NOT NULL CHECK (purpose IN ('login', 'set_password')),
    next_path TEXT NOT NULL DEFAULT '/admin',
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_google_auth_tickets_user ON google_auth_tickets(user_id);
CREATE INDEX IF NOT EXISTS idx_google_auth_tickets_expires ON google_auth_tickets(expires_at);
