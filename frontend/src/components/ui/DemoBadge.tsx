import { FlaskConical } from 'lucide-react';

export function DemoBadge({ label = 'Demo data' }: { label?: string }) {
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-dashed border-brass/60 px-2 py-0.5 text-2xs text-brass"
      title="Placeholder data for visual development. Not an AETHER result."
    >
      <FlaskConical size={12} aria-hidden="true" />
      {label}
    </span>
  );
}
