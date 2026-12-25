import React from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';

export default function ShortageBanner({ warning, feasible = true }) {
  if (!warning) {
    return (
      <div className="banner banner-success">
        <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: 1 }} />
        <div>
          <strong>Supply Sufficient:</strong> All predicted zone water demands and minimum
          essential requirements are fully satisfied.
        </div>
      </div>
    );
  }
  return (
    <div className={`banner ${feasible ? 'banner-warning' : 'banner-danger'}`}>
      <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
      <div>
        <strong>{feasible ? 'Supply Deficit Notice:' : 'Critical Shortage Alert:'}</strong>{' '}
        {warning}
      </div>
    </div>
  );
}
