import { motion, useReducedMotion } from 'framer-motion';
import { useMemo } from 'react';
import type { AgentRole, AgentStep, Handoff } from '../../types/domain';
import { AGENT_ROLES } from '../../types/domain';
import { roleLabel } from '../../utils/format';
import { agentIcon } from './agentMeta';

interface Props {
  steps: AgentStep[];
  handoffs: Handoff[];
  onSelect?: (role: AgentRole) => void;
  selected?: AgentRole | null;
  activeAgent?: AgentRole | null;
}

const W = 760;
const H = 230;

const stateStyle = (s: AgentStep['status']) => {
  switch (s) {
    case 'running':
      return { stroke: '#C9A86A', fill: 'rgba(201,168,106,0.16)', text: '#C9A86A', label: 'Running' };
    case 'completed':
      return { stroke: '#E8E4DA', fill: 'rgba(232,228,218,0.08)', text: '#E8E4DA', label: 'Completed' };
    case 'failed':
      return { stroke: '#C97070', fill: 'rgba(201,112,112,0.12)', text: '#C97070', label: 'Failed' };
    case 'retrying':
      return { stroke: '#D08C5B', fill: 'rgba(208,140,91,0.12)', text: '#D08C5B', label: 'Retrying' };
    default:
      return { stroke: '#4A5260', fill: 'rgba(255,255,255,0.03)', text: '#8D939E', label: 'Pending' };
  }
};

/**
 * Draws ONLY the agents that were selected for the run, in execution order.
 * Agents that were not selected are listed beneath the graph, never drawn
 * as part of the flow. Edge animation runs only while a step is actually running.
 */
export function TopologyGraph({ steps, handoffs, onSelect, selected, activeAgent }: Props) {
  const reduce = useReducedMotion();
  const active = useMemo(() => steps.filter((s) => s.status !== 'skipped').sort((a, b) => a.order - b.order), [steps]);
  const notSelected = AGENT_ROLES.filter((r) => !active.some((s) => s.role === r));

  const gap = active.length > 1 ? (W - 160) / (active.length - 1) : 0;
  const pos = (i: number) => ({ x: active.length > 1 ? 80 + i * gap : W / 2, y: H / 2 - 10 });

  if (active.length === 0) {
    return <p className="py-10 text-center text-sm text-muted">No agents were recorded for this run.</p>;
  }

  return (
    <div>
      <div className="scroll-x">
        <svg viewBox={`0 0 ${W} ${H}`} className="min-w-[560px]" role="img" aria-label={`Selected topology: ${active.map((s) => roleLabel[s.role]).join(' then ')}`}>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0 0 L10 5 L0 10 z" fill="#8FA3B8" />
            </marker>
          </defs>
          {active.slice(1).map((s, i) => {
            const a = pos(i);
            const b = pos(i + 1);
            const h = handoffs.find((x) => x.from === active[i].role && x.to === s.role);
            const rejected = h?.status === 'rejected';
            const isStepRunning = s.status === 'running' || activeAgent === s.role;
            const live = isStepRunning && active[i].status === 'completed';
            const d = `M${a.x + 38} ${a.y} C${a.x + gap / 2} ${a.y - 34}, ${b.x - gap / 2} ${b.y - 34}, ${b.x - 40} ${b.y}`;
            return (
              <g key={`${active[i].role}-${s.role}`}>
                <motion.path
                  d={d}
                  fill="none"
                  stroke={rejected ? '#C97070' : '#8FA3B8'}
                  strokeOpacity={h?.status === 'pending' || !h ? 0.35 : 0.85}
                  strokeWidth={1.6}
                  strokeDasharray={rejected ? '4 4' : undefined}
                  markerEnd="url(#arrow)"
                  initial={reduce ? false : { pathLength: 0 }}
                  animate={{ pathLength: 1 }}
                  transition={{ duration: 0.6, delay: 0.15 + i * 0.18, ease: [0.22, 1, 0.36, 1] }}
                />
                {live && !reduce && <path d={d} fill="none" stroke="#C9A86A" strokeWidth={2} className="flow-dash" />}
                <text x={(a.x + b.x) / 2} y={a.y - 34} textAnchor="middle" fill={rejected ? '#C97070' : '#8D939E'} fontSize="11">
                  {h ? (h.status === 'accepted' ? 'Handoff accepted' : h.status === 'rejected' ? 'Handoff rejected' : 'Awaiting handoff') : 'Handoff not recorded'}
                </text>
              </g>
            );
          })}
          {active.map((s, i) => {
            const p = pos(i);
            const isRunning = s.status === 'running' || activeAgent === s.role;
            const st = isRunning ? stateStyle('running') : stateStyle(s.status);
            const Icon = agentIcon[s.role];
            const isSel = selected === s.role;
            return (
              <motion.g
                key={s.role}
                initial={reduce ? false : { opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.35, delay: i * 0.12 }}
                style={{ transformOrigin: `${p.x}px ${p.y}px`, cursor: onSelect ? 'pointer' : 'default' }}
                onClick={() => onSelect?.(s.role)}
                onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onSelect?.(s.role)}
                tabIndex={onSelect ? 0 : undefined}
                role={onSelect ? 'button' : undefined}
                aria-label={`${roleLabel[s.role]}, ${st.label}${s.attempts > 1 ? `, ${s.attempts} attempts` : ''}`}
              >
                {isRunning && !reduce && (
                  <motion.circle cx={p.x} cy={p.y} r={44} fill="none" stroke="#C9A86A" strokeOpacity={0.4}
                    animate={{ r: [40, 48, 40], strokeOpacity: [0.45, 0.1, 0.45] }} transition={{ duration: 2.4, repeat: Infinity, ease: 'easeInOut' }} />
                )}
                <circle cx={p.x} cy={p.y} r={36} fill={st.fill} stroke={isSel ? '#C9A86A' : st.stroke} strokeWidth={isSel ? 2.4 : 1.6} />
                <foreignObject x={p.x - 11} y={p.y - 11} width={22} height={22}>
                  <Icon size={22} color={st.text} aria-hidden="true" />
                </foreignObject>
                <text x={p.x} y={p.y + 60} textAnchor="middle" fill="#E8E4DA" fontSize="13">{`${s.order}. ${roleLabel[s.role]}`}</text>
                <text x={p.x} y={p.y + 76} textAnchor="middle" fill={st.text} fontSize="11">
                  {st.label}{s.attempts > 1 ? ` · ${s.attempts} attempts` : ''}
                </text>
              </motion.g>
            );
          })}
        </svg>
      </div>
      {notSelected.length > 0 && (
        <p className="mt-2 text-2xs text-muted">
          Not selected for this run: {notSelected.map((r) => roleLabel[r]).join(', ')}.
        </p>
      )}
    </div>
  );
}
