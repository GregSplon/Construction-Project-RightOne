import pandas as pd
import sqlite3

DB = "contractors.db"
CSV = "output_contractors_clean.csv"

df = pd.read_csv(CSV, dtype=str).fillna("")
conn = sqlite3.connect(DB)
cur = conn.cursor()

db_cols = [r[1] for r in cur.execute("PRAGMA table_info(vendors);").fetchall()]
cols = [c for c in df.columns if c in db_cols]

if "place_id" not in cols:
    raise SystemExit("place_id missing (needed for upsert)")

col_list = ", ".join([f'"{c}"' for c in cols])
placeholders = ", ".join(["?"] * len(cols))
update_cols = [c for c in cols if c != "place_id"]
update_stmt = ", ".join([f'"{c}"=excluded."{c}"' for c in update_cols])

sql = f"""
INSERT INTO vendors ({col_list})
VALUES ({placeholders})
ON CONFLICT(place_id) DO UPDATE SET
{update_stmt};
"""

conn.executemany(sql, df[cols].values.tolist())
conn.commit()

print("Upserted rows:", len(df))
print("DB rows now:", cur.execute("SELECT COUNT(*) FROM vendors;").fetchone()[0])

conn.close()

