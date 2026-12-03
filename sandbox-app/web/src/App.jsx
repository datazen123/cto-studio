import { useEffect, useState } from "react";
import { money } from "./format.js";

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
// Demo key for SYNTHETIC data only. A real deployment uses Clerk sessions.
const HEADERS = { "x-api-key": import.meta.env.VITE_API_KEY ?? "demo-key-a" };

export default function App() {
  const [rows, setRows] = useState([]);
  const [explained, setExplained] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetch(`${API}/spend/by-carrier`, { headers: HEADERS })
      .then((r) => (r.ok ? r.json() : Promise.reject(r.statusText)))
      .then(setRows)
      .catch((e) => setError(String(e)));
  }, []);

  const explain = () =>
    fetch(`${API}/spend/explain`, { headers: HEADERS })
      .then((r) => r.json())
      .then(setExplained)
      .catch((e) => setError(String(e)));

  return (
    <main style={{ fontFamily: "system-ui", maxWidth: 720, margin: "2rem auto", padding: "0 1rem" }}>
      <h1>Parcel spend</h1>
      <p style={{ color: "#a33" }}>SYNTHETIC DATA — demo only</p>
      {error && <p role="alert">Error: {error}</p>}
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr><th align="left">Carrier</th><th align="right">Shipments</th><th align="right">Spend</th><th align="right">Avg</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.carrier}>
              <td>{r.carrier}</td>
              <td align="right">{r.shipments}</td>
              <td align="right">{money(r.total_spend)}</td>
              <td align="right">{money(r.avg_cost)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <button onClick={explain} style={{ marginTop: "1rem", padding: "0.5rem 1rem" }}>Explain this</button>
      {explained && (
        <section>
          <p>{explained.text}</p>
          <small>
            Provider: {explained.provider} · numbers verified: {explained.verified ? "yes" : "no (fell back)"}
          </small>
        </section>
      )}
    </main>
  );
}
