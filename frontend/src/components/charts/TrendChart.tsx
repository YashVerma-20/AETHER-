import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { TrendPoint } from '../../types/domain';
import { groupStyle } from '../../utils/format';
import { ChartTooltip } from './ChartTooltip';
import { GroupLegend } from './GroupLegend';
import { axisProps, chartTheme } from './theme';

/** Gaps (null) are drawn as breaks, never as zero. */
export function TrendChart({ data, yLabel = 'Quality', height = 260 }: { data: TrendPoint[]; yLabel?: string; height?: number }) {
  return (
    <div>
      <div style={{ height }} role="img" aria-label={`${yLabel} by group over batches`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
            <CartesianGrid stroke={chartTheme.grid} vertical={false} />
            <XAxis dataKey="label" {...axisProps} />
            <YAxis domain={[0, 1]} {...axisProps} width={40} />
            <Tooltip content={<ChartTooltip formatter={(v) => v.toFixed(2)} />} cursor={{ stroke: chartTheme.axis }} />
            {(['A', 'B', 'C'] as const).map((g) => (
              <Line
                key={g}
                type="monotone"
                dataKey={g}
                name={groupStyle[g].name}
                stroke={groupStyle[g].color}
                strokeWidth={g === 'C' ? 2.4 : 2}
                strokeDasharray={groupStyle[g].dash}
                dot={{ r: 3, fill: groupStyle[g].color, strokeWidth: 0 }}
                activeDot={{ r: 5 }}
                connectNulls={false}
                isAnimationActive
                animationDuration={900}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3"><GroupLegend /></div>
    </div>
  );
}
