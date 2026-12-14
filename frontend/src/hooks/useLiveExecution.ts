/**
 * Phase 8.4: Live Execution Hook (useLiveExecution).
 *
 * Connects to the backend Server-Sent Events stream:
 * GET /api/executions/{runId}/events
 *
 * Features:
 * - Real-time state accumulation from typed SSE events.
 * - Progressive tracking of active agent, step statuses, handoff links, and telemetry.
 * - Automatic termination on terminal events (execution_complete, execution_error).
 * - Clean teardown of EventSource on component unmount or runId change.
 * - Stores live execution state in executionStore for cross-page persistence.
 */

import { useEffect, useRef, useState } from 'react';
import { env } from '../config/env';
import { useExecutionStore } from '../store/executionStore';
import type {
  AgentRole,
  AgentStatus,
  AgentStep,
  Handoff,
  LiveExecutionEvent,
  LiveExecutionState,
} from '../types/domain';

const ROLE_MAP: Record<string, AgentRole> = {
  researcher: 'researcher',
  analyst: 'analyst',
  writer: 'writer',
  reviewer: 'reviewer',
};

function normalizeRole(name?: string): AgentRole | null {
  if (!name) return null;
  const lower = name.toLowerCase().trim();
  return ROLE_MAP[lower] ?? null;
}

export function useLiveExecution(runId: string | undefined) {
  const storeLiveRun = useExecutionStore((s) => (runId ? s.liveRuns[runId] : undefined));
  const setLiveRun = useExecutionStore((s) => s.setLiveRun);

  const [liveState, setLocalState] = useState<LiveExecutionState | null>(storeLiveRun || null);
  const esRef = useRef<EventSource | null>(null);
  const setLiveRunRef = useRef(setLiveRun);
  setLiveRunRef.current = setLiveRun;
  const storeLiveRunRef = useRef(storeLiveRun);
  storeLiveRunRef.current = storeLiveRun;

  useEffect(() => {
    if (!runId) {
      setLocalState(null);
      return;
    }

    const prevStored = storeLiveRunRef.current;
    // If store already has a finished state for this run, do not reconnect
    if (prevStored && !prevStored.isLive && prevStored.status !== 'running' && prevStored.status !== 'pending') {
      setLocalState(prevStored);
      return;
    }

    const initial: LiveExecutionState = prevStored || {
      runId,
      status: 'pending',
      currentAgent: null,
      completedAgents: [],
      selectedTopology: [],
      steps: [],
      handoffs: [],
      events: [],
      isLive: true,
      isConnected: false,
      error: null,
      startedAt: null,
      completedAt: null,
      totalTokens: 0,
      totalLatencyMs: 0,
      deliverable: null,
      finalAnswer: null,
    };

    let current = { ...initial };
    setLocalState(current);

    const baseUrl = env.apiBaseUrl || '';
    const url = `${baseUrl}/api/executions/${encodeURIComponent(runId)}/events`;

    const es = new EventSource(url);
    esRef.current = es;

    es.onopen = () => {
      current = { ...current, isConnected: true, error: null };
      setLocalState(current);
      setLiveRunRef.current(runId, current);
    };

    es.onerror = () => {
      // EventSource automatically retries; if closed or errored, update state
      if (es.readyState === EventSource.CLOSED) {
        current = { ...current, isConnected: false, isLive: false };
      } else {
        current = { ...current, isConnected: false };
      }
      setLocalState(current);
      setLiveRunRef.current(runId, current);
    };

    const handleEvent = (ev: MessageEvent) => {
      try {
        const data: LiveExecutionEvent = JSON.parse(ev.data);
        const nextEvents = [...current.events, data];

        switch (data.event_type) {
          case 'execution_start': {
            const rawTop = data.selected_topology || [];
            const topology: AgentRole[] = rawTop
              .map(normalizeRole)
              .filter((r): r is AgentRole => r !== null);

            const initialSteps: AgentStep[] = topology.map((role, idx) => ({
              role,
              order: idx + 1,
              status: 'pending' as AgentStatus,
              attempts: 1,
              latencyMs: null,
              tokensIn: null,
              tokensOut: null,
              startedAt: null,
              finishedAt: null,
              error: null,
              output: null,
            }));

            current = {
              ...current,
              status: 'running',
              startedAt: data.timestamp || new Date().toISOString(),
              selectedTopology: topology,
              steps: initialSteps,
              events: nextEvents,
            };
            break;
          }

          case 'agent_start': {
            const role = normalizeRole(data.agent_name);
            const updatedSteps = current.steps.map((s) => {
              if (role && s.role === role) {
                return {
                  ...s,
                  status: 'running' as AgentStatus,
                  startedAt: data.timestamp || new Date().toISOString(),
                };
              }
              return s;
            });

            current = {
              ...current,
              status: 'running',
              currentAgent: role,
              steps: updatedSteps,
              events: nextEvents,
            };
            break;
          }

          case 'agent_complete': {
            const role = normalizeRole(data.agent_name);
            const latency = data.latency_ms ?? 0;
            const promptTok = data.prompt_tokens ?? 0;
            const compTok = data.completion_tokens ?? 0;

            const updatedSteps = current.steps.map((s) => {
              if (role && s.role === role) {
                return {
                  ...s,
                  status: 'completed' as AgentStatus,
                  finishedAt: data.timestamp || new Date().toISOString(),
                  latencyMs: data.latency_ms ?? s.latencyMs,
                  tokensIn: data.prompt_tokens ?? s.tokensIn,
                  tokensOut: data.completion_tokens ?? s.tokensOut,
                  attempts: data.attempts ?? s.attempts,
                };
              }
              return s;
            });

            const completed = role && !current.completedAgents.includes(role)
              ? [...current.completedAgents, role]
              : current.completedAgents;

            current = {
              ...current,
              currentAgent: null,
              completedAgents: completed,
              steps: updatedSteps,
              totalTokens: current.totalTokens + promptTok + compTok,
              totalLatencyMs: current.totalLatencyMs + latency,
              events: nextEvents,
            };
            break;
          }

          case 'agent_failure': {
            const role = normalizeRole(data.agent_name);
            const latency = data.latency_ms ?? 0;
            const promptTok = data.prompt_tokens ?? 0;
            const compTok = data.completion_tokens ?? 0;

            const updatedSteps = current.steps.map((s) => {
              if (role && s.role === role) {
                return {
                  ...s,
                  status: 'failed' as AgentStatus,
                  finishedAt: data.timestamp || new Date().toISOString(),
                  latencyMs: data.latency_ms ?? s.latencyMs,
                  tokensIn: data.prompt_tokens ?? s.tokensIn,
                  tokensOut: data.completion_tokens ?? s.tokensOut,
                  attempts: data.attempts ?? s.attempts,
                  error: data.error_message ?? 'Agent execution failed',
                };
              }
              return s;
            });

            const completed = role && !current.completedAgents.includes(role)
              ? [...current.completedAgents, role]
              : current.completedAgents;

            current = {
              ...current,
              currentAgent: null,
              completedAgents: completed,
              steps: updatedSteps,
              totalTokens: current.totalTokens + promptTok + compTok,
              totalLatencyMs: current.totalLatencyMs + latency,
              events: nextEvents,
            };
            break;
          }

          case 'handoff': {
            const from = normalizeRole(data.handoff_from);
            const to = normalizeRole(data.handoff_to);
            if (from && to) {
              const status = data.handoff_status === 'ACCEPTED' ? 'accepted' : 'rejected';
              const newHandoff: Handoff = {
                from,
                to,
                status,
                validated: status === 'accepted',
                payloadSummary: `Handoff from ${from} to ${to} (${status})`,
              };
              const filtered = current.handoffs.filter((h) => !(h.from === from && h.to === to));
              current = {
                ...current,
                handoffs: [...filtered, newHandoff],
                events: nextEvents,
              };
            }
            break;
          }

          case 'execution_complete': {
            const finalOut = data.final_answer || data.final_output || data.deliverable || null;
            current = {
              ...current,
              status: 'completed',
              isLive: false,
              completedAt: data.timestamp || new Date().toISOString(),
              deliverable: finalOut ?? current.deliverable,
              finalAnswer: finalOut ?? current.finalAnswer,
              events: nextEvents,
            };
            useExecutionStore.getState().updateRun(runId, {
              status: 'completed',
              completedAt: current.completedAt,
              deliverable: current.deliverable,
              finalAnswer: current.finalAnswer,
              totalLatencyMs: current.totalLatencyMs,
              totalTokens: current.totalTokens,
              steps: current.steps,
              handoffs: current.handoffs,
            });
            es.close();
            break;
          }

          case 'execution_error': {
            current = {
              ...current,
              status: 'failed',
              isLive: false,
              error: data.error_message || 'Execution error occurred',
              completedAt: data.timestamp || new Date().toISOString(),
              events: nextEvents,
            };
            useExecutionStore.getState().updateRun(runId, {
              status: 'failed',
              completedAt: current.completedAt,
              totalLatencyMs: current.totalLatencyMs,
              totalTokens: current.totalTokens,
              steps: current.steps,
              handoffs: current.handoffs,
            });
            es.close();
            break;
          }

          default:
            current = { ...current, events: nextEvents };
            break;
        }

        setLocalState({ ...current });
        setLiveRunRef.current(runId, { ...current });
      } catch (err) {
        console.warn('Failed to parse SSE execution event:', err);
      }
    };

    // Listen to standard message as well as named event types
    es.onmessage = handleEvent;
    [
      'execution_start',
      'agent_start',
      'agent_complete',
      'agent_failure',
      'handoff',
      'execution_complete',
      'execution_error',
    ].forEach((name) => {
      es.addEventListener(name, handleEvent as EventListener);
    });

    return () => {
      es.close();
    };
  }, [runId]);

  return {
    liveState,
    isLive: Boolean(liveState?.isLive),
    isConnected: Boolean(liveState?.isConnected),
    currentAgent: liveState?.currentAgent ?? null,
    events: liveState?.events ?? [],
  };
}
