PRAGMA foreign_keys = ON;

-- Main table: superset of all columns across your pipeline
CREATE TABLE IF NOT EXISTS vendors (
  vendor_id               INTEGER PRIMARY KEY AUTOINCREMENT,

  -- Identity / dedupe anchors
  place_id                TEXT UNIQUE,          -- Google place id
  name                    TEXT NOT NULL,
  website                 TEXT,
  phone                   TEXT,
  address                 TEXT,
  maps_url                TEXT,

  -- Sourcing / search context
  division_guess          TEXT,
  city_query              TEXT,
  state_query             TEXT,
  source_query            TEXT,

  -- Google types
  primary_type            TEXT,
  types                   TEXT,                 -- semicolon separated

  -- Metrics (kept as TEXT to survive blanks; cast in queries)
  rating                  TEXT,
  reviews                 TEXT,

  -- Notes
  notes                   TEXT,                 -- manual notes (blank default)
  notes_auto              TEXT,                 -- scraper snippet
  notes_clean             TEXT,                 -- 2-sentence AI rewrite

  -- Email enrichment
  emails_found            TEXT,                 -- semicolon separated
  best_email              TEXT,

  -- Classification enrichment
  supplier_or_contractor  TEXT,                 -- supplier/contractor/both/unknown
  supplier_score          TEXT,                 -- numeric stored as text
  contractor_score        TEXT,                 -- numeric stored as text

  -- Light bookkeeping
  created_at              TEXT DEFAULT (datetime('now')),
  updated_at              TEXT DEFAULT (datetime('now'))
);

-- Handy indexes for typical filtering
CREATE INDEX IF NOT EXISTS idx_vendors_state           ON vendors(state_query);
CREATE INDEX IF NOT EXISTS idx_vendors_city            ON vendors(city_query);
CREATE INDEX IF NOT EXISTS idx_vendors_division        ON vendors(division_guess);
CREATE INDEX IF NOT EXISTS idx_vendors_soc             ON vendors(supplier_or_contractor);
CREATE INDEX IF NOT EXISTS idx_vendors_primary_type    ON vendors(primary_type);
CREATE INDEX IF NOT EXISTS idx_vendors_name            ON vendors(name);
CREATE INDEX IF NOT EXISTS idx_vendors_website         ON vendors(website);

-- If you often sort/filter by these, indexes help even as TEXT (SQLite will still use them)
CREATE INDEX IF NOT EXISTS idx_vendors_rating          ON vendors(rating);
CREATE INDEX IF NOT EXISTS idx_vendors_reviews         ON vendors(reviews);
CREATE INDEX IF NOT EXISTS idx_vendors_contractor_score ON vendors(contractor_score);
CREATE INDEX IF NOT EXISTS idx_vendors_supplier_score   ON vendors(supplier_score);

-- Dropped table (AICleanUp output)
CREATE TABLE IF NOT EXISTS vendors_dropped (
  dropped_id              INTEGER PRIMARY KEY AUTOINCREMENT,
  place_id                TEXT,
  name                    TEXT,
  website                 TEXT,
  phone                   TEXT,
  address                 TEXT,
  maps_url                TEXT,

  division_guess          TEXT,
  city_query              TEXT,
  state_query             TEXT,
  source_query            TEXT,

  primary_type            TEXT,
  types                   TEXT,

  rating                  TEXT,
  reviews                 TEXT,

  notes                   TEXT,
  notes_auto              TEXT,
  notes_clean             TEXT,

  emails_found            TEXT,
  best_email              TEXT,

  supplier_or_contractor  TEXT,
  supplier_score          TEXT,
  contractor_score        TEXT,

  drop_reason             TEXT,
  dropped_at              TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_dropped_reason ON vendors_dropped(drop_reason);
CREATE INDEX IF NOT EXISTS idx_dropped_state  ON vendors_dropped(state_query);
