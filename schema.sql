CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    is_vip INTEGER DEFAULT 0,
    vip_expiry TEXT,
    joined_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pronostics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_name TEXT NOT NULL,
    league TEXT,
    prediction TEXT NOT NULL,
    odds REAL,
    match_date TEXT,
    is_free INTEGER DEFAULT 0,
    analysis TEXT,
    confidence TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vip_codes (
    code TEXT PRIMARY KEY,
    duration_days INTEGER NOT NULL,
    is_used INTEGER DEFAULT 0,
    used_by INTEGER
);

CREATE TABLE IF NOT EXISTS payments (
    transaction_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    amount INTEGER,
    plan_days INTEGER,
    status TEXT DEFAULT 'PENDING',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
