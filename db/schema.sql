-- Silicon Atlas accounts and RTL-to-layout jobs (Cloudflare D1). Paste into the D1 console once.
-- What is stored about a person: their GitHub id, login, display name and avatar URL. No e-mail, no password,
-- no GitHub token. Sessions are stored as SHA-256 hashes. DELETE /api/me erases everything.
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,            -- GitHub numeric user id
  login TEXT NOT NULL,
  name TEXT,
  avatar TEXT,
  public INTEGER NOT NULL DEFAULT 0, -- 1 = progress shown on the public profile
  created INTEGER NOT NULL,
  seen INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS users_login ON users(login COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS sessions (
  hash TEXT PRIMARY KEY,             -- SHA-256 of the cookie value
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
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
