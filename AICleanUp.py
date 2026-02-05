"""
AICleanUp.py - Clean + filter + rewrite contractor/supplier CSV.

INPUT:   input_contractors.csv
OUTPUT:  output_contractors_clean.csv
DROPPED: dropped_rows.csv
CACHE:   llm_cache.json

Requires:
  pip install pandas openai

Auth:
  Set env var OPENAI_API_KEY
"""

import os
import re
import json
import time
import hashlib
from pathlib import Path
from typing import Dict, List, Any, Tuple

import pandas as pd


# ---------------- CONFIG ----------------
INPUT_CSV = "vendors_enriched.csv"

OUTPUT_CSV = "output_contractors_clean.csv"
DROPPED_CSV = "dropped_rows.csv"

CACHE_PATH = Path("llm_cache.json")

NOTES_SOURCE_COL = "notes_auto"
NOTES_OUTPUT_COL = "notes_clean"

NOTES_CHAR_CAP = 800
BATCH_SIZE = 100
SLEEP_BETWEEN_CALLS_SEC = 0.25

MODEL_REWRITE = "gpt-4.1-mini"
USE_LLM_REWRITE = True

MIN_CONTRACTOR_SCORE = None  # e.g., 2 or 3
KEEP_IF_SUPPLIER_OR_CONTRACTOR_BLANK = True
ENABLE_DEDUP = True
# --------------------------------------


# ---------- Your exact headers ----------
COL_CITY = "city_query"
COL_STATE = "state_query"
COL_NAME = "name"
COL_PHONE = "phone"
COL_WEBSITE = "website"
COL_PRIMARY_TYPE = "primary_type"
COL_TYPES = "types"
COL_NOTES_AUTO = "notes_auto"
COL_SUPPLIER_OR_CONTRACTOR = "supplier_or_contractor"
COL_CONTRACTOR_SCORE = "contractor_score"


# ---------- Utility ----------
def norm(s: Any) -> str:
    return ("" if s is None else str(s)).strip().lower()

def safe_float(x: Any) -> Tuple[bool, float]:
    try:
        s = norm(x)
        if s == "":
            return False, 0.0
        return True, float(s)
    except Exception:
        return False, 0.0

def load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_cache(cache: dict) -> None:
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

def stable_key(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# ---------- Rule-based filtering ----------
BAD_NAME_PATTERNS = [
    r"\bwalmart\b", r"\bace hardware\b", r"\btractor supply\b", r"\bhome depot\b",
    r"\blowe'?s\b", r"\bmenards\b", r"\bcostco\b", r"\btarget\b", r"\bbest buy\b",
    r"\bwalgreens\b", r"\bcvs\b", r"\bstarbucks\b",
]

BAD_TYPE_KEYWORDS = [
    "auto", "vehicle", "tire", "oil_change", "transmission", "autobody", "body_shop",
    "dentist", "doctor", "hospital", "pharmacy", "chiropractor", "clinic", "urgent_care",
    "restaurant", "bar", "cafe", "bakery", "movie", "theater",
    "grocery", "convenience", "clothing", "beauty", "salon", "spa", "nail",
    "bank", "atm", "insurance", "real_estate", "lawyer", "attorney",
    "school", "university", "church",
]

GOOD_TYPE_KEYWORDS = [
    "general_contractor", "construction", "contractor", "builder",
    "demolition", "excavation", "concrete", "masonry",
    "roof", "siding", "insulation", "drywall", "painting", "flooring", "carpentry",
    "electric", "plumb", "hvac", "mechanical",
    "steel", "fabricat", "glazing", "glass", "door", "hardware", "lumber",
    "building_material", "supply", "supplier",
]

def hard_drop(name: str, primary_type: str, types: str) -> Tuple[bool, str]:
    n = norm(name)
    pt = norm(primary_type)
    t = norm(types)

    for pat in BAD_NAME_PATTERNS:
        if re.search(pat, n):
            return True, "name_blacklist_chain_or_retail"

    bad_hit = any(k in pt or k in t for k in BAD_TYPE_KEYWORDS)
    good_hit = any(k in pt or k in t for k in GOOD_TYPE_KEYWORDS)

    if bad_hit and not good_hit:
        return True, "type_blacklist_consumer_nonconstruction"

    return False, ""


# ---------- LLM rewrite ----------
REWRITE_SYSTEM = """You write concise, factual contractor/supplier descriptions for commercial construction users.
Rules:
- Output JSON only.
- Each description MUST be exactly 2 sentences.
- Use only the provided fields; do NOT invent years in business, certifications, ownership, licensing, awards, or specialties not stated.
- Keep it readable and specific (what they do + where).
- If input is thin, write a cautious but useful 2-sentence description without guessing.
"""

def call_openai_json(system: str, user: str, model: str) -> dict:
    from openai import OpenAI
    client = OpenAI()

    resp = client.chat.completions.create(
        model=model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )

    content = resp.choices[0].message.content
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        print("\n--- LLM returned non-JSON ---\n")
        print(content)
        raise

def build_rewrite_rows(df_batch: pd.DataFrame) -> List[Dict[str, Any]]:
    rows = []
    for _, r in df_batch.iterrows():
        rows.append({
            "id": str(r["_row_id"]),
            "name": str(r.get(COL_NAME, "")),
            "location": f"{r.get(COL_CITY,'')}, {r.get(COL_STATE,'')}".strip().strip(","),
            "primary_type": str(r.get(COL_PRIMARY_TYPE, "")),
            "types": str(r.get(COL_TYPES, "")),
            "supplier_or_contractor": str(r.get(COL_SUPPLIER_OR_CONTRACTOR, "")),
            "notes_auto": str(r.get(COL_NOTES_AUTO, ""))[:NOTES_CHAR_CAP],
        })
    return rows

def rewrite_batch(df_batch: pd.DataFrame, cache: dict) -> Dict[str, str]:
    rows = build_rewrite_rows(df_batch)
    payload = {"task": "rewrite", "rows": rows, "model": MODEL_REWRITE}
    key = stable_key(payload)

    if key in cache:
        data = cache[key]
    else:
        user_prompt = f"""
Create a cleaned 2-sentence description for each company.

Return JSON in exactly this format:
{{
  "results": [
    {{ "id": "ROW_ID", "description": "Sentence one. Sentence two." }},
    ...
  ]
}}

INPUT:
{json.dumps({"companies": rows}, ensure_ascii=False)}
"""
        data = call_openai_json(REWRITE_SYSTEM, user_prompt, MODEL_REWRITE)
        cache[key] = data
        save_cache(cache)

    results = data.get("results", [])
    id_to_desc = {}
    for item in results:
        _id = str(item.get("id", "")).strip()
        desc = str(item.get("description", "")).strip()
        if _id:
            id_to_desc[_id] = desc
    return id_to_desc


# ---------- Pipeline helpers ----------
def ensure_headers(df: pd.DataFrame) -> None:
    required = [
        COL_NAME, COL_CITY, COL_STATE, COL_PRIMARY_TYPE, COL_TYPES,
        COL_NOTES_AUTO, COL_SUPPLIER_OR_CONTRACTOR, COL_CONTRACTOR_SCORE,
        COL_PHONE, COL_WEBSITE
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in CSV: {missing}")

def dedupe(df: pd.DataFrame) -> pd.DataFrame:
    if not ENABLE_DEDUP:
        return df

    def phone_digits(x: Any) -> str:
        return re.sub(r"\D+", "", norm(x))

    out = df.copy()
    out["_phone_digits"] = out[COL_PHONE].apply(phone_digits)
    out["_name_norm"] = out[COL_NAME].apply(norm)
    out["_website_norm"] = out[COL_WEBSITE].apply(norm)

    has_phone = out["_phone_digits"].str.len() > 0
    df_phone = out[has_phone].drop_duplicates(subset=["_name_norm", "_phone_digits"], keep="first")

    df_nophone = out[~has_phone]
    has_site = df_nophone["_website_norm"].str.len() > 0
    df_site = df_nophone[has_site].drop_duplicates(subset=["_name_norm", "_website_norm"], keep="first")

    df_nosite = df_nophone[~has_site]

    out2 = pd.concat([df_phone, df_site, df_nosite], ignore_index=True)
    out2.drop(columns=["_phone_digits", "_name_norm", "_website_norm"], inplace=True, errors="ignore")
    return out2

def supplier_contractor_filter(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    s = df[COL_SUPPLIER_OR_CONTRACTOR].apply(norm)
    keep = s.isin(["supplier", "contractor"])
    if KEEP_IF_SUPPLIER_OR_CONTRACTOR_BLANK:
        keep = keep | (s == "")

    dropped = df[~keep].copy()
    if len(dropped) > 0:
        dropped["drop_reason"] = "supplier_or_contractor_not_supplier_or_contractor"

    kept = df[keep].copy()
    return kept, dropped

def contractor_score_filter(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    if MIN_CONTRACTOR_SCORE is None:
        return df, df.iloc[0:0].copy()

    def ok(x: Any) -> bool:
        has, val = safe_float(x)
        if not has:
            return True
        return val >= float(MIN_CONTRACTOR_SCORE)

    mask = df[COL_CONTRACTOR_SCORE].apply(ok)
    dropped = df[~mask].copy()
    if len(dropped) > 0:
        dropped["drop_reason"] = f"contractor_score_below_{MIN_CONTRACTOR_SCORE}"
    kept = df[mask].copy()
    return kept, dropped


def main():
    in_path = Path(INPUT_CSV)
    if not in_path.exists():
        raise FileNotFoundError(f"Could not find input CSV: {INPUT_CSV}")

    df = pd.read_csv(in_path, dtype=str).fillna("")
    ensure_headers(df)

    df["_row_id"] = df.index.astype(str)
    df[COL_NOTES_AUTO] = df[COL_NOTES_AUTO].astype(str).str[:NOTES_CHAR_CAP]

    df = dedupe(df)

    dropped_all = []

    # HARD DROP (fixed, index-aligned reasons)
    drop_flags = []
    reasons = []
    for _, r in df.iterrows():
        drop, reason = hard_drop(r.get(COL_NAME, ""), r.get(COL_PRIMARY_TYPE, ""), r.get(COL_TYPES, ""))
        drop_flags.append(drop)
        reasons.append(reason)

    drop_mask = pd.Series(drop_flags, index=df.index)
    reason_series = pd.Series(reasons, index=df.index)

    df_dropped_hard = df[drop_mask].copy()
    if len(df_dropped_hard) > 0:
        df_dropped_hard["drop_reason"] = reason_series.loc[df_dropped_hard.index].values
        dropped_all.append(df_dropped_hard)

    df = df[~drop_mask].copy()

    # supplier_or_contractor filter
    df, df_dropped_soc = supplier_contractor_filter(df)
    if len(df_dropped_soc) > 0:
        dropped_all.append(df_dropped_soc)

    # optional contractor_score threshold
    df, df_dropped_score = contractor_score_filter(df)
    if len(df_dropped_score) > 0:
        dropped_all.append(df_dropped_score)

    # LLM rewrite
    if USE_LLM_REWRITE:
        if not os.environ.get("OPENAI_API_KEY", "").strip():
            raise EnvironmentError("OPENAI_API_KEY is not set in your environment.")

        df[NOTES_OUTPUT_COL] = ""
        cache = load_cache()

        for start in range(0, len(df), BATCH_SIZE):
            batch = df.iloc[start:start + BATCH_SIZE]
            id_to_desc = rewrite_batch(batch, cache)
            df.loc[batch.index, NOTES_OUTPUT_COL] = batch["_row_id"].map(id_to_desc).fillna("")
            time.sleep(SLEEP_BETWEEN_CALLS_SEC)

    # write outputs
    df_out = df.drop(columns=["_row_id"], errors="ignore").copy()
    df_out.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

    if dropped_all:
        df_drop = pd.concat(dropped_all, ignore_index=True)
        df_drop = df_drop.drop(columns=["_row_id"], errors="ignore")
        df_drop.to_csv(DROPPED_CSV, index=False, encoding="utf-8")
    else:
        empty = df_out.iloc[0:0].copy()
        empty["drop_reason"] = ""
        empty.to_csv(DROPPED_CSV, index=False, encoding="utf-8")

    print(f"Saved kept rows:    {OUTPUT_CSV}  ({len(df_out)} rows)")
    print(f"Saved dropped rows: {DROPPED_CSV}")


if __name__ == "__main__":
    main()
