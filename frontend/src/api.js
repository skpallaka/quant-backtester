const BASE = "/api";

async function request(path, options) {
  const res = await fetch(BASE + path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
  return body;
}

export const listStrategies = () => request("/strategies").then((b) => b.strategies);
export const listBacktests = () => request("/backtests");
export const getBacktest = (id) => request(`/backtests/${id}`);
export const createBacktest = (payload) =>
  request("/backtests", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
