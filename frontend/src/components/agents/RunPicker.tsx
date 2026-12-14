import { useNavigate } from 'react-router-dom';
import { useRuns } from '../../hooks/queries';
import { useExecutionStore } from '../../store/executionStore';
import { Select } from '../ui/Field';

/** Lets run-scoped pages switch run. Session runs (real API) are listed first. */
export function RunPicker({ basePath, current }: { basePath: string; current: string | undefined }) {
  const navigate = useNavigate();
  const session = useExecutionStore((s) => s.runs);
  const { data } = useRuns();
  const remote = data?.data ?? [];
  const all = [...session, ...remote.filter((r) => !session.some((s) => s.runId === r.runId))];
  if (all.length === 0) return null;
  return (
    <label className="flex items-center gap-2 text-[13px] text-slateblue">
      <span className="hidden sm:inline">Run</span>
      <Select
        aria-label="Select run"
        className="h-9 w-56"
        value={current ?? all[0].runId}
        onChange={(e) => navigate(`${basePath}/${encodeURIComponent(e.target.value)}`)}
      >
        {all.map((r) => (
          <option key={r.runId} value={r.runId}>
            {r.runId} · Group {r.group === 'CUSTOM' ? 'custom' : r.group}
          </option>
        ))}
      </Select>
    </label>
  );
}
