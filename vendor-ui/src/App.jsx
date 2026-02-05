import { useEffect, useMemo, useState } from "react";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [stateCode, setStateCode] = useState("ND");
  const [q, setQ] = useState("roofing");
  const [limit, setLimit] = useState(50);

  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  const url = useMemo(() => {
    const params = new URLSearchParams();
    if (stateCode) params.set("state", stateCode);
    if (q) params.set("q", q);
    params.set("limit", String(limit));
    return `${API}/vendors?${params.toString()}`;
  }, [stateCode, q, limit]);

  async function load() {
    setLoading(true);
    setErr("");
    try {
      const r = await fetch(url);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const data = await r.json();
      setRows(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(String(e));
      setRows([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div style={{ padding: 16, fontFamily: "system-ui", maxWidth: 1100, margin: "0 auto" }}>
      <h1 style={{ marginBottom: 8 }}>Vendor Browser</h1>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        <label>
          State{" "}
          <input value={stateCode} onChange={(e) => setStateCode(e.target.value.toUpperCase())} style={{ width: 60 }} />
        </label>

        <label style={{ flex: 1, minWidth: 240 }}>
          Query{" "}
          <input value={q} onChange={(e) => setQ(e.target.value)} style={{ width: "100%" }} />
        </label>

        <label>
          Limit{" "}
          <input
            type="number"
            value={limit}
            min={1}
            max={500}
            onChange={(e) => setLimit(Number(e.target.value))}
            style={{ width: 90 }}
          />
        </label>

        <button onClick={load} disabled={loading}>
          {loading ? "Loading..." : "Search"}
        </button>
      </div>

      <div style={{ marginTop: 10, opacity: 0.8 }}>
        <div><strong>GET</strong> {url}</div>
        <div>Results: {rows.length}</div>
      </div>

      {err && (
        <pre style={{ marginTop: 12, color: "crimson", background: "#fee", padding: 12, borderRadius: 8 }}>
          {err}
        </pre>
      )}

      <div style={{ marginTop: 12, display: "grid", gap: 10 }}>
        {rows.map((v) => (
          <div key={v.vendor_id} style={{ border: "1px solid #3333", padding: 12, borderRadius: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
              <div>
                <div style={{ fontSize: 18, fontWeight: 700 }}>{v.name || "(no name)"}</div>
                <div style={{ opacity: 0.85 }}>
                  {v.city_query}, {v.state_query} • {v.division_guess}
                </div>
              </div>

              <div style={{ textAlign: "right" }}>
                <div>⭐ {v.rating ?? "—"} ({v.reviews ?? 0})</div>
                <div style={{ opacity: 0.85 }}>{v.primary_type}</div>
              </div>
            </div>

            <div style={{ marginTop: 8, display: "flex", gap: 12, flexWrap: "wrap" }}>
              {v.website && (
                <a href={v.website} target="_blank" rel="noreferrer">
                  Website
                </a>
              )}
              {v.maps_url && (
                <a href={v.maps_url} target="_blank" rel="noreferrer">
                  Maps
                </a>
              )}
              {v.best_email && <span><strong>Email:</strong> {v.best_email}</span>}
              {v.phone && <span><strong>Phone:</strong> {v.phone}</span>}
            </div>

            {v.notes_clean && (
              <div style={{ marginTop: 8, opacity: 0.9 }}>
                {String(v.notes_clean).slice(0, 220)}
                {String(v.notes_clean).length > 220 ? "…" : ""}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
