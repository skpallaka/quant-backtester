import { useEffect, useState } from "react";
import { STRATEGY_PARAMS, defaultsFor } from "./strategyParams.js";

export default function BacktestForm({ strategies, onSubmit, busy }) {
  const [ticker, setTicker] = useState("SPY");
  const [start, setStart] = useState("2023-01-01");
  const [end, setEnd] = useState("2023-12-31");
  const [initialCash, setInitialCash] = useState(100000);
  const [costBps, setCostBps] = useState(5);
  const [strategy, setStrategy] = useState("");
  const [params, setParams] = useState({});

  useEffect(() => {
    if (!strategy && strategies.length) pick(strategies[0]);
  }, [strategies]); // eslint-disable-line react-hooks/exhaustive-deps

  function pick(name) {
    setStrategy(name);
    setParams(defaultsFor(name));
  }

  function submit(e) {
    e.preventDefault();
    onSubmit({
      ticker: ticker.trim().toUpperCase(),
      start,
      end,
      strategy,
      strategy_params: params,
      initial_cash: Number(initialCash),
      cost_bps: Number(costBps),
    });
  }

  const setParam = (p, raw) =>
    setParams({ ...params, [p.name]: p.type === "bool" ? raw : raw === "" ? "" : Number(raw) });

  return (
    <form onSubmit={submit} className="card form">
      <h2>New backtest</h2>
      <label>Ticker<input value={ticker} onChange={(e) => setTicker(e.target.value)} required /></label>
      <div className="row">
        <label>Start<input type="date" value={start} onChange={(e) => setStart(e.target.value)} required /></label>
        <label>End<input type="date" value={end} onChange={(e) => setEnd(e.target.value)} required /></label>
      </div>
      <div className="row">
        <label>Initial cash<input type="number" min="0" value={initialCash} onChange={(e) => setInitialCash(e.target.value)} /></label>
        <label>Cost (bps)<input type="number" min="0" step="any" value={costBps} onChange={(e) => setCostBps(e.target.value)} /></label>
      </div>
      <label>Strategy
        <select value={strategy} onChange={(e) => pick(e.target.value)}>
          {strategies.map((s) => <option key={s}>{s}</option>)}
        </select>
      </label>
      <fieldset>
        <legend>Parameters</legend>
        {(STRATEGY_PARAMS[strategy] || []).map((p) =>
          p.type === "bool" ? (
            <label key={p.name} className="check">
              <input type="checkbox" checked={!!params[p.name]} onChange={(e) => setParam(p, e.target.checked)} />
              {p.name}
            </label>
          ) : (
            <label key={p.name}>{p.name}
              <input type="number" step={p.type === "int" ? 1 : "any"} value={params[p.name] ?? ""} onChange={(e) => setParam(p, e.target.value)} />
            </label>
          )
        )}
      </fieldset>
      <button type="submit" disabled={busy || !strategy}>{busy ? "Running…" : "Run backtest"}</button>
    </form>
  );
}
