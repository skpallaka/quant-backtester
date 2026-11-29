import { useCallback, useEffect, useState } from "react";
import * as api from "./api.js";
import BacktestForm from "./BacktestForm.jsx";
import ResultView from "./ResultView.jsx";
import History from "./History.jsx";

const POLL_MS = 1500;
const isActive = (r) => r && (r.status === "pending" || r.status === "running");

export default function App() {
  const [strategies, setStrategies] = useState([]);
  const [runs, setRuns] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [run, setRun] = useState(null);
  const [error, setError] = useState(null);

  const refreshRuns = useCallback(() => api.listBacktests().then(setRuns).catch(() => {}), []);

  useEffect(() => {
    api.listStrategies().then(setStrategies).catch((e) => setError(`Cannot reach API: ${e.message}`));
    refreshRuns();
  }, [refreshRuns]);

  // Poll the selected run until it leaves pending/running.
  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false, timer;
    const tick = async () => {
      try {
        const r = await api.getBacktest(selectedId);
        if (cancelled) return;
        setRun(r);
        if (isActive(r)) timer = setTimeout(tick, POLL_MS);
        else refreshRuns();
      } catch (e) {
        if (!cancelled) setError(e.message);
      }
    };
    tick();
    return () => { cancelled = true; clearTimeout(timer); };
  }, [selectedId, refreshRuns]);

  async function submit(payload) {
    setError(null);
    try {
      const { id } = await api.createBacktest(payload);
      setRun({ ...payload, status: "pending" });
      setSelectedId(id);
      refreshRuns();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <main>
      <h1>Quant Backtester</h1>
      {error && <div className="banner error">{error}</div>}
      <div className="layout">
        <aside>
          <BacktestForm strategies={strategies} onSubmit={submit} busy={isActive(run)} />
          <History runs={runs} selectedId={selectedId} onSelect={setSelectedId} />
        </aside>
        <section><ResultView run={run} /></section>
      </div>
    </main>
  );
}
