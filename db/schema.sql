-- Silicon Atlas accounts and RTL-to-layout jobs (Cloudflare D1). Paste into the D1 console once.
-- Readers sign in with Google (or GitHub where configured) and fill a short profile with explicit consent.
-- Stored per reader: the sign-in provider's id, verified e-mail, name, picture URL, an optional designation,
-- consent time, sign-up and last-seen times, and one row per day the reader opened the site.
-- Never stored: passwords or provider tokens. Sessions are stored as SHA-256 hashes. DELETE /api/me erases everything.
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  provider TEXT NOT NULL,            -- google | github
  sub TEXT NOT NULL,                 -- the provider's stable user id
  email TEXT,                        -- verified e-mail (Google); NULL for GitHub
  name TEXT,
  avatar TEXT,
  designation TEXT,                  -- optional: student | fresher | engineer | lead | manager | teacher | other
  consent INTEGER,                   -- unix time the reader accepted the privacy notice
  created INTEGER NOT NULL,
  seen INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS users_provider_sub ON users(provider, sub);
CREATE INDEX IF NOT EXISTS users_email ON users(email COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS sessions (
  hash TEXT PRIMARY KEY,             -- SHA-256 of the cookie value
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS activity (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  day TEXT NOT NULL,                 -- YYYY-MM-DD (UTC) on which the reader opened the site
  PRIMARY KEY (user_id, day)
);
CREATE INDEX IF NOT EXISTS activity_day ON activity(day);
CREATE TABLE IF NOT EXISTS progress (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  data TEXT NOT NULL,                -- JSON: lessons read, problems solved, interview practice, activity days
  updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  top TEXT NOT NULL,
  period REAL NOT NULL,
  utilization INTEGER NOT NULL,
  source TEXT NOT NULL,
  status TEXT NOT NULL,              -- queued | running | done | failed
  created INTEGER NOT NULL,
  started INTEGER,
  finished INTEGER,
  metrics TEXT,                      -- JSON
  log TEXT                           -- last lines of the flow log
);
CREATE INDEX IF NOT EXISTS jobs_user ON jobs(user_id, created);
CREATE TABLE IF NOT EXISTS job_files (
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  name TEXT NOT NULL,                -- layout.png | final.gds.gz | timing.rpt | ...
  type TEXT NOT NULL,
  data BLOB NOT NULL,
  PRIMARY KEY (job_id, name)
);
