import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts';
import type { ParetoPoint } from '../../types/domain';
import { fmtMs, groupStyle } from '../../utils/format';
import { GroupLegend } from './GroupLegend';
import { axisProps, chartTheme } from './theme';

const shapes = { A: 'triangle', B: 'square', C: 'circle' } as const;

function ParetoTip({ active, payload }: { active?: boolean; payload?: Array<{ payload: ParetoPoint }> }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-control border hairline bg-[rgba(11,14,19,0.96)] px-3 py-2 text-xs">
      <div className="text-bone">{p.id} · Group {p.group}</div>
      <div className="text-slateblue">Quality {p.quality.toFixed(2)} · {fmtMs(p.latencyMs)}</div>
      {p.onFrontier && <div className="text-brass">On the Pareto frontier</div>}
    </div>
  );
}

export function ParetoChart({ points, height = 300 }: { points: ParetoPoint[]; height?: number }) {
  const frontier = points.filter((p) => p.onFrontier).sort((a, b) => a.latencyMs - b.latencyMs);
  return (
    <div>
      <div style={{ height }} role="img" aria-label="Quality versus latency trade-off with Pareto frontier">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 12, right: 16, bottom: 8, left: -8 }}>
            <CartesianGrid stroke={chartTheme.grid} />
            <XAxis type="number" dataKey="latencyMs" name="Latency" {...axisProps} tickFormatter={(v: number) => fmtMs(v)} />
            <YAxis type="number" dataKey="quality" name="Quality" domain={[0.5, 1]} {...axisProps} width={44} />
            <ZAxis range={[70, 70]} />
            <Tooltip content={<ParetoTip />} cursor={{ strokeDasharray: '3 3', stroke: chartTheme.axis }} />
            <Scatter data={frontier} line={{ stroke: '#C9A86A', strokeWidth: 1.5, strokeDasharray: '4 3' }} shape={() => <g />} legendType="none" isAnimationActive={false} />
            {(['A', 'B', 'C'] as const).map((g) => (
              <Scatter key={g} name={groupStyle[g].name} data={points.filter((p) => p.group === g)} fill={groupStyle[g].color} shape={shapes[g]} animationDuration={700} />
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <GroupLegend />
        <span className="text-2xs text-muted">Marker shape: A triangle, B square, C circle. Brass dashed line = frontier.</span>
      </div>
    </div>
  );
}
