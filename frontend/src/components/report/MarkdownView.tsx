import type { ReactNode } from 'react';

/**
 * Minimal, safe Markdown renderer (headings, lists, paragraphs, code fences,
 * inline code and bold). No HTML is injected. Swap for react-markdown later if needed.
 */
function inline(text: string): ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((p, i) => {
    if (p.startsWith('`') && p.endsWith('`')) return <code key={i} className="rounded bg-white/5 px-1 font-mono text-[0.9em]">{p.slice(1, -1)}</code>;
    if (p.startsWith('**') && p.endsWith('**')) return <strong key={i} className="font-medium text-bone">{p.slice(2, -2)}</strong>;
    return p;
  });
}

export function MarkdownView({ source }: { source: string }) {
  const lines = source.replace(/\r\n/g, '\n').split('\n');
  const out: ReactNode[] = [];
  let list: string[] = [];
  let ordered = false;
  let code: string[] | null = null;

  const flushList = () => {
    if (!list.length) return;
    const items = list.map((l, i) => <li key={i}>{inline(l)}</li>);
    out.push(ordered ? <ol key={out.length} className="list-decimal space-y-1 pl-5">{items}</ol> : <ul key={out.length} className="list-disc space-y-1 pl-5">{items}</ul>);
    list = [];
  };

  lines.forEach((line) => {
    if (line.startsWith('```')) {
      if (code) {
        out.push(<pre key={out.length} className="surface-data overflow-auto rounded-card p-3 font-mono text-xs">{code.join('\n')}</pre>);
        code = null;
      } else {
        flushList();
        code = [];
      }
      return;
    }
    if (code) return void code.push(line);
    const ul = line.match(/^\s*[-*]\s+(.*)/);
    const ol = line.match(/^\s*\d+\.\s+(.*)/);
    if (ul || ol) {
      const isOl = Boolean(ol);
      if (list.length && isOl !== ordered) flushList();
      ordered = isOl;
      list.push((ul ?? ol)![1]);
      return;
    }
    flushList();
    const h = line.match(/^(#{1,3})\s+(.*)/);
    if (h) {
      const lvl = h[1].length;
      const cls = lvl === 1 ? 'font-serif text-2xl text-bone' : lvl === 2 ? 'mt-2 text-lg text-bone' : 'text-base text-bone';
      out.push(<p key={out.length} role="heading" aria-level={lvl + 1} className={cls}>{h[2]}</p>);
    } else if (line.startsWith('> ')) {
      out.push(<blockquote key={out.length} className="border-l-2 border-brass/60 pl-3 text-slateblue">{inline(line.slice(2))}</blockquote>);
    } else if (line.trim()) {
      out.push(<p key={out.length}>{inline(line)}</p>);
    }
  });
  flushList();
  if (code) out.push(<pre key={out.length} className="surface-data overflow-auto rounded-card p-3 font-mono text-xs">{(code as string[]).join('\n')}</pre>);

  return <div className="space-y-3 text-[15px] leading-relaxed text-bone/90">{out}</div>;
}
