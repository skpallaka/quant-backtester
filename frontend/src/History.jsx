export default function History({ runs, selectedId, onSelect }) {
  return (
    <div className="card">
      <h2>Recent runs</h2>
      {runs.length === 0 && <p className="muted">No runs yet.</p>}
      <ul className="history">
        {runs.map((r) => (
          <li key={r.id}>
            <button className={r.id === selectedId ? "active" : ""} onClick={() => onSelect(r.id)}>
              <span>{r.ticker} · {r.strategy}</span>
              <span className={`badge ${r.status}`}>{r.status}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
