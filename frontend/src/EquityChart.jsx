// Dependency-free SVG line chart of the equity curve.
export default function EquityChart({ data }) {
  if (!data?.length) return null;
  const W = 720, H = 260, P = { l: 64, r: 12, t: 12, b: 24 };
  const values = data.map((d) => d.equity);
  const min = Math.min(...values), max = Math.max(...values);
  const span = max - min || 1;
  const x = (i) => P.l + (i / Math.max(data.length - 1, 1)) * (W - P.l - P.r);
  const y = (v) => P.t + (1 - (v - min) / span) * (H - P.t - P.b);
  const path = data.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d.equity).toFixed(1)}`).join(" ");
  const ticks = [0, 0.5, 1].map((f) => min + f * span);
  const fmt = (v) => v.toLocaleString(undefined, { maximumFractionDigits: 0 });

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Equity curve">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} className="grid" />
          <text x={P.l - 6} y={y(t) + 4} textAnchor="end" className="axis">{fmt(t)}</text>
        </g>
      ))}
      <text x={P.l} y={H - 6} className="axis">{data[0].date}</text>
      <text x={W - P.r} y={H - 6} textAnchor="end" className="axis">{data[data.length - 1].date}</text>
      <path d={path} className="line" />
    </svg>
  );
}
