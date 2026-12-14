import { useMemo } from 'react';
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { Posterior } from '../../types/domain';
import { roleLabel } from '../../utils/format';
import { betaCurve, betaMean } from '../../utils/stats';
import { ChartTooltip } from './ChartTooltip';
import { axisProps, chartTheme } from './theme';

/** Renders Beta(alpha, beta) supplied by the backend. The curve is computed, never invented. */
export function PosteriorChart({ posterior, height = 220 }: { posterior: Posterior; height?: number }) {
  const data = useMemo(() => betaCurve(posterior.alpha, posterior.beta), [posterior.alpha, posterior.beta]);
  const mean = betaMean(posterior.alpha, posterior.beta);
  return (
    <div style={{ height }} role="img" aria-label={`Posterior of ${roleLabel[posterior.role]} success probability`}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 16, right: 12, bottom: 0, left: -20 }}>
          <defs>
            <linearGradient id={`post-${posterior.role}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#8FA3B8" stopOpacity={0.35} />
              <stop offset="100%" stopColor="#8FA3B8" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={chartTheme.grid} vertical={false} />
          <XAxis dataKey="x" type="number" domain={[0, 1]} {...axisProps} tickCount={6} />
          <YAxis {...axisProps} width={40} tick={false} />
          <Tooltip content={<ChartTooltip formatter={(v) => v.toFixed(2)} />} labelFormatter={(l: number) => `p = ${l}`} />
          <Area type="monotone" dataKey="density" name="Density" stroke="#8FA3B8" strokeWidth={2} fill={`url(#post-${posterior.role})`} animationDuration={900} />
          <ReferenceLine x={Math.round(mean * 1000) / 1000} stroke="#E8E4DA" strokeDasharray="4 4" label={{ value: 'mean', fill: '#E8E4DA', fontSize: 11, position: 'top' }} />
          {posterior.thompsonSample !== null && (
            <ReferenceLine x={posterior.thompsonSample} stroke="#C9A86A" strokeWidth={2} label={{ value: 'sample', fill: '#C9A86A', fontSize: 11, position: 'insideTopRight' }} />
          )}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
