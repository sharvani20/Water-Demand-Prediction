import React from 'react';

const PRIORITY_LABELS = {
  5: 'P5 · Critical',
  4: 'P4 · High',
  3: 'P3 · Medium',
  2: 'P2 · Standard',
  1: 'P1 · Low',
};

export default function PriorityBadge({ level }) {
  const n = Math.max(1, Math.min(5, Number(level) || 1));
  return <span className={`badge badge-p${n}`}>{PRIORITY_LABELS[n]}</span>;
}
