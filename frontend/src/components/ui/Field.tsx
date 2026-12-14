import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react';
import { cn } from '../../utils/cn';

const control =
  'w-full rounded-control border border-[color:var(--line)] bg-black/30 px-3 text-sm text-bone placeholder:text-ink-400 transition-colors hover:border-[color:var(--line-strong)] focus:border-brass/60 focus:outline-none';

export function Field({ label, hint, error, children, htmlFor }: { label: string; hint?: string; error?: string | null; children: ReactNode; htmlFor: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-[13px] text-slateblue">{label}</label>
      {children}
      {error ? <p className="text-2xs text-status-fail" role="alert">{error}</p> : hint ? <p className="text-2xs text-muted">{hint}</p> : null}
    </div>
  );
}

export const Input = ({ className, ...p }: InputHTMLAttributes<HTMLInputElement>) => <input className={cn(control, 'h-10', className)} {...p} />;
export const Textarea = ({ className, ...p }: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea className={cn(control, 'min-h-[140px] py-2.5 leading-relaxed', className)} {...p} />;
const chevron =
  "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%238FA3B8' stroke-width='1.6'%3E%3Cpath d='M4 6l4 4 4-4'/%3E%3C/svg%3E\")";

export const Select = ({ className, children, style, ...p }: SelectHTMLAttributes<HTMLSelectElement>) => (
  <select
    className={cn(control, 'h-10 appearance-none bg-no-repeat pr-9 [&>option]:bg-ink-900', className)}
    style={{ backgroundImage: chevron, backgroundPosition: 'right 10px center', ...style }}
    {...p}
  >
    {children}
  </select>
);
