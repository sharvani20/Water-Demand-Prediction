import React from 'react';
import { FileDown, CalendarClock, Scale, BarChart3, SlidersHorizontal } from 'lucide-react';
import { api } from '../api';

export default function ReportsPage({ activeCity }) {
  if (!activeCity) {
    return <div className="card empty-state">Select a city to download reports.</div>;
  }

  const reports = [
    {
      title: 'Demand Forecast Report (CSV)',
      description:
        'Exports all generated next-day and 7-day demand predictions, model names, assumed weather, and data sources.',
      url: api.downloadUrl(`/api/reports/forecast.csv?city_id=${activeCity.id}`),
      icon: CalendarClock,
    },
    {
      title: 'Optimal Allocation Results (CSV)',
      description:
        'Exports zone-by-zone LP optimal allocations, unmet demand, minimum essential thresholds, and proportional comparison.',
      url: api.downloadUrl(`/api/reports/allocation.csv?city_id=${activeCity.id}`),
      icon: Scale,
    },
    {
      title: 'Model Performance Report (CSV)',
      description:
        'Exports chronological training/validation/test MAE, RMSE, R², date ranges, and selected model flags.',
      url: api.downloadUrl(`/api/reports/model-performance.csv?city_id=${activeCity.id}`),
      icon: BarChart3,
    },
    {
      title: 'Scenario Comparison Report (CSV)',
      description:
        'Exports Normal, 10%, 25%, 50%, and custom shortage simulation summaries with shortage warnings and optimization gains.',
      url: api.downloadUrl(`/api/reports/scenarios.csv?city_id=${activeCity.id}`),
      icon: SlidersHorizontal,
    },
  ];

  return (
    <div>
      <div className="banner banner-info">
        <div>
          <strong>Reports for {activeCity.name}:</strong> All downloadable CSVs are generated live
          from PostgreSQL records for the selected city.
          {activeCity.is_synthetic && (
            <> Data is classified as <strong>SYNTHETIC</strong> demonstration data.</>
          )}
        </div>
      </div>

      <div className="grid-2">
        {reports.map((r) => {
          const Icon = r.icon;
          return (
            <div key={r.title} className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                  <div className="summary-icon">
                    <Icon size={18} />
                  </div>
                  <h3 className="card-title">{r.title}</h3>
                </div>
                <p style={{ fontSize: 13, color: '#4a647c', marginTop: 4 }}>{r.description}</p>
              </div>
              <div style={{ marginTop: 14 }}>
                <a className="btn btn-primary" href={r.url} download>
                  <FileDown size={15} />
                  Download CSV
                </a>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
