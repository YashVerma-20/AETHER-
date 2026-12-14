import { motion } from 'framer-motion';
import type { RubricScores } from '../../types/domain';
import { fmtScore } from '../../utils/format';

const labels: Record<keyof RubricScores, string> = {
  correctness: 'Correctness',
  completeness: 'Completeness',
  coherence: 'Coherence',
  relevance: 'Relevance',
};

/** Rubric dimensions as defined by the frozen rubric. No weighting is applied here. */
export function ScoreBars({ scores }: { scores: RubricScores }) {
  return (
    <ul className="space-y-4">
      {(Object.keys(labels) as Array<keyof RubricScores>).map((k, i) => {
        const v = scores[k];
        return (
          <li key={k}>
            <div className="mb-1.5 flex justify-between text-[13px]">
              <span className="text-bone">{labels[k]}</span>
              <span className={v === null ? 'text-muted' : 'num text-bone'}>{fmtScore(v)}</span>
            </div>
            <div className="relative h-2 overflow-hidden rounded-full bg-white/[0.06]">
              {v === null ? (
                <div className="absolute inset-0 bg-[repeating-linear-gradient(135deg,transparent_0_6px,rgba(232,228,218,0.08)_6px_8px)]" aria-hidden="true" />
              ) : (
                <motion.div
                  className="h-full rounded-full bg-brass"
                  initial={{ width: 0 }}
                  animate={{ width: `${v * 100}%` }}
                  transition={{ duration: 0.7, delay: i * 0.07, ease: [0.22, 1, 0.36, 1] }}
                />
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
