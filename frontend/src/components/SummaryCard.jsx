import React from 'react';

export default function SummaryCard({ label, value, hint, icon: Icon, accent = '' }) {
  return (
    <div className={`summary-card ${accent ? `accent-${accent}` : ''}`}>
      <div>
        <div className="summary-label">{label}</div>
        <div className="summary-value">{value}</div>
        {hint && <div className="summary-hint">{hint}</div>}
      </div>
      {Icon && (
        <div className="summary-icon">
          <Icon size={18} />
        </div>
      )}
    </div>
  );
}
