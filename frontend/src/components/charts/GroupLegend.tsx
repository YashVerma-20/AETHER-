import { groupStyle } from '../../utils/format';

export function GroupLegend({ groups = ['A', 'B', 'C'] }: { groups?: Array<'A' | 'B' | 'C'> }) {
  return (
    <div className="flex flex-wrap gap-4 text-2xs text-slateblue">
      {groups.map((g) => (
        <span key={g} className="inline-flex items-center gap-2">
          <svg width="22" height="6" aria-hidden="true">
            <line x1="0" y1="3" x2="22" y2="3" stroke={groupStyle[g].color} strokeWidth="2" strokeDasharray={groupStyle[g].dash} />
          </svg>
          {groupStyle[g].name}
        </span>
      ))}
    </div>
  );
}
