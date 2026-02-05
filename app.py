import sqlite3
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB = "contractors.db"

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/vendors")
def vendors(state: str | None = None, q: str | None = None, limit: int = 100):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    sql = "SELECT * FROM vendors WHERE 1=1"
    params = []

    if state:
        sql += " AND state_query = ?"
        params.append(state)

    if q:
        sql += " AND (name LIKE ? OR notes_clean LIKE ? OR notes_auto LIKE ?)"
        like = f"%{q}%"
        params += [like, like, like]

    sql += " LIMIT ?"
    params.append(limit)

    cur.execute(sql, params)
    rows = [dict(r) for r in cur.fetchall()]
    con.close()
    return rows
