import { BookOpenText, LineChart, PenLine, ShieldCheck, type LucideIcon } from 'lucide-react';
import type { AgentRole } from '../../types/domain';

export const agentIcon: Record<AgentRole, LucideIcon> = {
  researcher: BookOpenText,
  analyst: LineChart,
  writer: PenLine,
  reviewer: ShieldCheck,
};

export const agentDuty: Record<AgentRole, string> = {
  researcher: 'Gathers evidence and sources.',
  analyst: 'Structures and interprets findings.',
  writer: 'Produces the final deliverable. Always required.',
  reviewer: 'Checks the deliverable against the task.',
};
