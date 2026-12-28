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
-- release 18: "Report a mistake" from any chapter. Erased with the account.
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  page TEXT NOT NULL,                -- e.g. vol25.html
  anchor TEXT NOT NULL,              -- chapter id, e.g. xlscrc
  kind TEXT NOT NULL,                -- typo | wrong | unclear | broken | other
  quote TEXT,                        -- the text the reader selected (up to 300 characters)
  body TEXT NOT NULL,                -- what is wrong (up to 2000 characters)
  status TEXT NOT NULL DEFAULT 'open', -- open | fixed | declined
  created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS reports_status ON reports(status, created);
CREATE INDEX IF NOT EXISTS reports_user ON reports(user_id, created);
-- release 21: chapter ratings, the opt-in leaderboard and route certificates. All erased with the account.
CREATE TABLE IF NOT EXISTS ratings (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  page TEXT NOT NULL,                -- e.g. vol28.html
  anchor TEXT NOT NULL,              -- chapter id
  value INTEGER NOT NULL,            -- 1 clear, -1 not clear
  updated INTEGER NOT NULL,
  PRIMARY KEY (user_id, page, anchor)
);
CREATE INDEX IF NOT EXISTS ratings_chapter ON ratings(page, anchor);
CREATE TABLE IF NOT EXISTS board (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,   -- present = the reader chose to appear
  joined INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS certs (
  id TEXT PRIMARY KEY,               -- random, shown in the verification link
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  route TEXT NOT NULL,               -- route id, e.g. rtl
  name TEXT NOT NULL,                -- the reader's name when issued
  lessons INTEGER NOT NULL,          -- lessons read on the route when issued
  labs INTEGER NOT NULL,             -- problems proved on the route when issued
  issued INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS certs_user_route ON certs(user_id, route);
