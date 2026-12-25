import React from 'react';
import { Info } from 'lucide-react';

export default function SyntheticDataNotice({ city }) {
  if (!city?.is_synthetic) return null;
  return (
    <div className="banner banner-info">
      <Info size={16} style={{ flexShrink: 0, marginTop: 2 }} />
      <div>
        <strong>Synthetic Data Notice:</strong> The active city{' '}
        <strong>{city.name}</strong> uses <strong>SYNTHETIC</strong> demonstration data, not real
        municipal consumption or weather records. Model metrics reflect performance on synthetic
        data only and must not be claimed as real-world municipal accuracy without field validation.
      </div>
    </div>
  );
}
