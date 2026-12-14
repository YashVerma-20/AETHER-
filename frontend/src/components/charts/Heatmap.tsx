import type { HeatCell } from '../../types/domain';
import { AGENT_ROLES } from '../../types/domain';
import { roleLabel } from '../../utils/format';

/** Sequential single-hue (slate blue) scale. Empty cells are hatched, not coloured as low. */
export function Heatmap({ cells }: { cells: HeatCell[] }) {
  const domains = Array.from(new Set(cells.map((c) => c.domain)));
  const get = (r: string, d: string) => cells.find((c) => c.role === r && c.domain === d);
  return (
    <div className="scroll-x">
      <table className="w-full min-w-[460px] border-separate border-spacing-1 text-xs">
        <caption className="sr-only">Mean quality by agent and domain</caption>
        <thead>
          <tr>
            <th className="w-24" />
            {domains.map((d) => (
              <th key={d} scope="col" className="pb-1 text-left font-normal text-muted">{d}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {AGENT_ROLES.map((r) => (
            <tr key={r}>
              <th scope="row" className="pr-2 text-left font-normal text-bone">{roleLabel[r]}</th>
              {domains.map((d) => {
                const c = get(r, d);
                const q = c?.meanQuality ?? null;
                return (
                  <td
                    key={d}
                    title={q === null ? 'No eligible samples' : `${q.toFixed(2)} from ${c?.samples} samples`}
                    className="h-12 rounded-md px-2 align-bottom"
                    style={
                      q === null
                        ? { backgroundImage: 'repeating-linear-gradient(135deg,transparent 0 6px,rgba(232,228,218,0.07) 6px 8px)' }
                        : { background: `rgba(143,163,184,${0.12 + Math.max(0, q - 0.5) * 1.5})` }
                    }
                  >
                    <span className={q === null ? 'text-muted' : 'num text-bone'}>{q === null ? 'n/a' : q.toFixed(2)}</span>
                    {c && <span className="ml-1 text-2xs text-muted">n={c.samples}</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
