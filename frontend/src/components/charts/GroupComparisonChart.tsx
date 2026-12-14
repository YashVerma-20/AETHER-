import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { GroupSummary } from '../../types/domain';
import { fmtInt, fmtMs, fmtPct, fmtScore, groupStyle } from '../../utils/format';
import { Tabs } from '../ui/Tabs';
import { ChartTooltip } from './ChartTooltip';
import { axisProps, chartTheme } from './theme';

type Metric = 'successRate' | 'meanQuality' | 'meanLatencyMs' | 'meanTokens';
const metrics: Array<{ key: Metric; label: string; fmt: (v: number) => string }> = [
  { key: 'successRate', label: 'Success', fmt: (v) => fmtPct(v) },
  { key: 'meanQuality', label: 'Quality', fmt: (v) => fmtScore(v) },
  { key: 'meanLatencyMs', label: 'Latency', fmt: (v) => fmtMs(v) },
  { key: 'meanTokens', label: 'Tokens', fmt: (v) => fmtInt(v) },
];

export function GroupComparisonChart({ groups, height = 240 }: { groups: GroupSummary[]; height?: number }) {
  const [metric, setMetric] = useState<Metric>('successRate');
  const m = metrics.find((x) => x.key === metric)!;
  const rows = groups.map((g) => ({ name: `Group ${g.group}`, group: g.group, value: g[metric], runs: g.runs }));
  const missing = rows.filter((r) => r.value === null);
  const plotted = rows.map((r) => ({ ...r, value: r.value ?? undefined }));

  return (
    <div>
      <Tabs items={metrics.map(({ key, label }) => ({ key, label }))} value={metric} onChange={setMetric} className="mb-4" />
      <div style={{ height }} role="img" aria-label={`${m.label} by experimental group`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={plotted} margin={{ top: 20, right: 8, bottom: 0, left: -12 }} barCategoryGap="32%">
            <CartesianGrid stroke={chartTheme.grid} vertical={false} />
            <XAxis dataKey="name" {...axisProps} />
            <YAxis {...axisProps} width={48} tickFormatter={(v: number) => m.fmt(v)} />
            <Tooltip content={<ChartTooltip formatter={m.fmt} />} cursor={{ fill: 'rgba(232,228,218,0.04)' }} />
            <Bar dataKey="value" name={m.label} radius={[6, 6, 0, 0]} maxBarSize={56} animationDuration={800}>
              {plotted.map((r) => (
                <Cell key={r.group} fill={groupStyle[r.group].color} fillOpacity={r.group === 'C' ? 0.95 : 0.7} />
              ))}
              <LabelList dataKey="value" position="top" formatter={(v: unknown) => (typeof v === 'number' ? m.fmt(v) : '')} style={{ fill: '#E8E4DA', fontSize: 11 }} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      {missing.length > 0 && (
        <p className="mt-2 text-2xs text-muted">
          Not measured for {missing.map((r) => r.name).join(', ')}. Missing values are omitted, not shown as zero.
        </p>
      )}
    </div>
  );
}
