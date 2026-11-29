// Constructor params per strategy (mirrors src/quant_backtester/strategies/*).
// The API's /strategies endpoint only returns names, so defaults live here.
export const STRATEGY_PARAMS = {
  moving_average_crossover: [
    { name: "short_window", type: "int", default: 20 },
    { name: "long_window", type: "int", default: 50 },
    { name: "allow_short", type: "bool", default: false },
  ],
  rsi: [
    { name: "period", type: "int", default: 14 },
    { name: "oversold", type: "float", default: 30 },
    { name: "overbought", type: "float", default: 70 },
    { name: "allow_short", type: "bool", default: false },
  ],
  momentum: [
    { name: "lookback", type: "int", default: 20 },
    { name: "allow_short", type: "bool", default: false },
  ],
  mean_reversion: [
    { name: "window", type: "int", default: 20 },
    { name: "z_threshold", type: "float", default: 1.0 },
    { name: "allow_short", type: "bool", default: false },
  ],
};

export const defaultsFor = (strategy) =>
  Object.fromEntries((STRATEGY_PARAMS[strategy] || []).map((p) => [p.name, p.default]));
