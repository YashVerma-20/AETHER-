import { NOT_MEASURED } from '../../utils/format';

interface Item {
  name?: string | number;
  value?: number | string | Array<number | string> | null;
  color?: string;
  dataKey?: string | number;
}

export function ChartTooltip({
  active,
  payload,
  label,
  formatter,
}: {
  active?: boolean;
  payload?: Item[];
  label?: string | number;
  formatter?: (v: number) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-control border hairline bg-[rgba(11,14,19,0.96)] px-3 py-2 text-xs shadow-glass">
      {label !== undefined && <div className="mb-1 text-muted">{label}</div>}
      {payload.map((p, i) => (
        <div key={`${p.dataKey ?? i}`} className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-sm" style={{ background: p.color }} aria-hidden="true" />
          <span className="text-slateblue">{p.name}</span>
          <span className="num ml-auto text-bone">
            {typeof p.value === 'number' ? (formatter ? formatter(p.value) : p.value) : NOT_MEASURED}
          </span>
        </div>
      ))}
    </div>
  );
}
