import EquityChart from "./EquityChart.jsx";

const pct = (v) => `${(v * 100).toFixed(2)}%`;

export default function ResultView({ run }) {
  if (!run) return <div className="card muted">Run a backtest or pick one from history.</div>;

  const head = <h2>{run.ticker} · {run.strategy} <span className={`badge ${run.status}`}>{run.status}</span></h2>;

  if (run.status === "pending" || run.status === "running")
    return <div className="card">{head}<p className="muted">Waiting for the worker…</p></div>;
  if (run.status === "failed")
    return <div className="card">{head}<p className="error">{run.error || "Backtest failed."}</p></div>;

  // The DB column may come back as an object or a JSON string depending on driver.
  const result = typeof run.result === "string" ? JSON.parse(run.result) : run.result;
  if (!result) return <div className="card">{head}</div>;
  const m = result.metrics, ci = m.bootstrap_mean_daily_return_95ci;
  const stats = [
    ["Total return", pct(m.total_return)],
    ["Sharpe ratio", m.sharpe_ratio.toFixed(2)],
    ["Max drawdown", pct(m.max_drawdown)],
    ["Trades", m.num_trades],
    ["Final equity", m.final_equity.toLocaleString(undefined, { maximumFractionDigits: 0 })],
    ["Mean daily return 95% CI", `${pct(ci.lower)} … ${pct(ci.upper)}`],
  ];

  return (
    <div className="card">
      {head}
      <div className="stats">
        {stats.map(([k, v]) => <div key={k} className="stat"><span>{k}</span><strong>{v}</strong></div>)}
      </div>
      <EquityChart data={result.equity_curve} />
    </div>
  );
}
