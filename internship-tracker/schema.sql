PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS applications (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 company TEXT NOT NULL CHECK(length(company) BETWEEN 1 AND 120),
 position TEXT NOT NULL CHECK(length(position) BETWEEN 1 AND 160),
 url TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'applied' CHECK(status IN ('applied','test','interview','offer','rejected')),
 applied_on TEXT NOT NULL,
 deadline TEXT,
 next_action TEXT NOT NULL DEFAULT '',
 notes TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_applications_owner ON applications(user_id, applied_on);
CREATE TABLE IF NOT EXISTS status_history (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
 status TEXT NOT NULL CHECK(status IN ('applied','test','interview','offer','rejected')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 name TEXT NOT NULL CHECK(name IN ('tracker_opened','application_created','status_changed','application_deleted')),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_events_owner_time ON events(user_id, created_at);
