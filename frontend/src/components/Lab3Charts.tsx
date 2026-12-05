import React from 'react';

export interface BarDatum {
  label: string;
  value: number;
  value2?: number;
  color: string;
  color2?: string;
}

export const SimpleBarChart: React.FC<{
  title: string;
  subtitle?: string;
  data: BarDatum[];
  unit?: string;
  legend1?: string;
  legend2?: string;
}> = ({ title, subtitle, data, unit = '', legend1, legend2 }) => {
  const maxVal = Math.max(
    1,
    ...data.flatMap((d) => [Math.abs(d.value), d.value2 !== undefined ? Math.abs(d.value2) : 0])
  );

  return (
    <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 flex flex-col gap-3">
      <div>
        <h4 className="text-xs font-bold text-gray-100 uppercase tracking-wide">{title}</h4>
        {subtitle && <p className="text-[11px] text-gray-400 mt-0.5">{subtitle}</p>}
      </div>

      {(legend1 || legend2) && (
        <div className="flex items-center gap-4 text-[11px] text-gray-300">
          {legend1 && (
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm inline-block" style={{ backgroundColor: data[0]?.color || '#38bdf8' }} />
              {legend1}
            </span>
          )}
          {legend2 && (
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm inline-block" style={{ backgroundColor: data[0]?.color2 || '#34d399' }} />
              {legend2}
            </span>
          )}
        </div>
      )}

      <div className="space-y-2.5">
        {data.map((d) => {
          const w1 = Math.max(2, Math.round((Math.abs(d.value) / maxVal) * 100));
          const w2 = d.value2 !== undefined ? Math.max(2, Math.round((Math.abs(d.value2) / maxVal) * 100)) : 0;
          return (
            <div key={d.label} className="space-y-1">
              <div className="flex justify-between text-[11px]">
                <span className="text-gray-300 font-medium truncate max-w-[55%]">{d.label}</span>
                <span className="font-mono text-gray-200">
                  {d.value.toLocaleString(undefined, { maximumFractionDigits: 2 })}{unit}
                  {d.value2 !== undefined && (
                    <span className="text-emerald-300 ml-2">
                      / {d.value2.toLocaleString(undefined, { maximumFractionDigits: 2 })}{unit}
                    </span>
                  )}
                </span>
              </div>
              <div className="w-full bg-gray-900 rounded-full h-2.5 overflow-hidden">
                <div className="h-full rounded-full transition-all duration-300" style={{ width: `${w1}%`, backgroundColor: d.color }} />
              </div>
              {d.value2 !== undefined && (
                <div className="w-full bg-gray-900 rounded-full h-2 overflow-hidden">
                  <div className="h-full rounded-full transition-all duration-300" style={{ width: `${w2}%`, backgroundColor: d.color2 || '#34d399' }} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export interface LineSeries {
  name: string;
  color: string;
  points: { x: number; y: number }[];
}

export const SimpleLineChart: React.FC<{
  title: string;
  subtitle?: string;
  xLabel: string;
  yLabel: string;
  series: LineSeries[];
}> = ({ title, subtitle, xLabel, yLabel, series }) => {
  const allPts = series.flatMap((s) => s.points);
  if (allPts.length === 0) {
    return (
      <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 text-xs text-gray-500">
        {title}: No data available.
      </div>
    );
  }

  const xs = Array.from(new Set(allPts.map((p) => p.x))).sort((a, b) => a - b);
  const minY = Math.min(0, ...allPts.map((p) => p.y));
  const maxY = Math.max(1e-6, ...allPts.map((p) => p.y));
  const ySpan = maxY - minY || 1;

  const W = 460;
  const H = 220;
  const padL = 54;
  const padR = 18;
  const padT = 18;
  const padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const xPos = (x: number) => {
    if (xs.length <= 1) return padL + plotW / 2;
    const idx = xs.indexOf(x);
    return padL + (idx / (xs.length - 1)) * plotW;
  };
  const yPos = (y: number) => padT + plotH - ((y - minY) / ySpan) * plotH;

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => minY + t * ySpan);

  return (
    <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 flex flex-col gap-2">
      <div>
        <h4 className="text-xs font-bold text-gray-100 uppercase tracking-wide">{title}</h4>
        {subtitle && <p className="text-[11px] text-gray-400 mt-0.5">{subtitle}</p>}
      </div>

      <div className="flex flex-wrap gap-3 text-[11px]">
        {series.map((s) => (
          <span key={s.name} className="flex items-center gap-1.5 text-gray-300">
            <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: s.color }} />
            {s.name}
          </span>
        ))}
      </div>

      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-52 select-none">
        {yTicks.map((tv, i) => {
          const py = yPos(tv);
          return (
            <g key={i}>
              <line x1={padL} y1={py} x2={W - padR} y2={py} stroke="#1f2937" strokeWidth="1" />
              <text x={padL - 6} y={py + 3} textAnchor="end" fill="#9ca3af" fontSize="9">
                {tv >= 1000 ? `${(tv / 1000).toFixed(1)}k` : tv.toFixed(tv < 5 ? 2 : 0)}
              </text>
            </g>
          );
        })}

        {xs.map((xv) => {
          const px = xPos(xv);
          return (
            <text key={xv} x={px} y={H - 12} textAnchor="middle" fill="#9ca3af" fontSize="9">
              {xv}
            </text>
          );
        })}

        <text x={W / 2} y={H - 1} textAnchor="middle" fill="#6b7280" fontSize="9">
          {xLabel}
        </text>
        <text x={11} y={H / 2} textAnchor="middle" fill="#6b7280" fontSize="9" transform={`rotate(-90 11 ${H / 2})`}>
          {yLabel}
        </text>

        {series.map((s) => {
          const sorted = [...s.points].sort((a, b) => a.x - b.x);
          const dStr = sorted
            .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xPos(p.x).toFixed(1)} ${yPos(p.y).toFixed(1)}`)
            .join(' ');
          return (
            <g key={s.name}>
              <path d={dStr} fill="none" stroke={s.color} strokeWidth="2.2" />
              {sorted.map((p) => (
                <circle key={p.x} cx={xPos(p.x)} cy={yPos(p.y)} r="3.8" fill={s.color} stroke="#0b0f19" strokeWidth="1.2">
                  <title>{`${s.name} (${p.x}): ${p.y}`}</title>
                </circle>
              ))}
            </g>
          );
        })}
      </svg>
    </div>
  );
};
