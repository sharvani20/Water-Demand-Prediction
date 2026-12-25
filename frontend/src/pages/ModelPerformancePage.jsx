import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { api, formatLiters } from '../api';
import SyntheticDataNotice from '../components/SyntheticDataNotice';

export default function ModelPerformancePage({ activeCity }) {
  const [evals, setEvals] = useState([]);
  const [zones, setZones] = useState([]);
  const [zoneId, setZoneId] = useState('all');
  const [avp, setAvp] = useState(null);

  useEffect(() => {
    if (!activeCity) return;
    api.get(`/api/models/evaluations?city_id=${activeCity.id}`).then(setEvals).catch(() => setEvals([]));
    api.get(`/api/zones?city_id=${activeCity.id}`).then(setZones).catch(() => setZones([]));
    setZoneId('all');
  }, [activeCity]);

  useEffect(() => {
    if (!activeCity) return;
    const zq = zoneId !== 'all' ? `&zone_id=${zoneId}` : '';
    api
      .get(`/api/models/actual-vs-predicted?city_id=${activeCity.id}${zq}&limit=90`)
      .then(setAvp)
      .catch(() => setAvp(null));
  }, [activeCity, zoneId]);

  if (!activeCity) {
    return <div className="card empty-state">Select a city to view model evaluation metrics.</div>;
  }

  // Latest run evaluations only
  const latestRunId = evals[0]?.training_run_id;
  const latestEvals = latestRunId ? evals.filter((e) => e.training_run_id === latestRunId) : [];
  const selectedEval = latestEvals.find((e) => e.is_selected);

  const errorBarData = latestEvals.map((e) => ({
    model: e.model_name.replace(' (7-Day Avg)', ''),
    'Val RMSE': Math.round(e.val_rmse),
    'Test RMSE': Math.round(e.test_rmse),
    'Test MAE': Math.round(e.test_mae),
  }));

  const r2BarData = latestEvals.map((e) => ({
    model: e.model_name.replace(' (7-Day Avg)', ''),
    'Val R²': e.val_r2,
    'Test R²': e.test_r2,
  }));

  const importanceData = selectedEval?.feature_importance
    ? Object.entries(selectedEval.feature_importance)
        .slice(0, 10)
        .map(([feature, importance]) => ({ feature, importance }))
    : [];

  return (
    <div>
      <SyntheticDataNotice city={activeCity} />

      {latestEvals.length === 0 ? (
        <div className="card empty-state">
          No trained models found for {activeCity.name}. Go to <strong>Model Training</strong> to train and evaluate Baseline, Random Forest, and XGBoost.
        </div>
      ) : (
        <>
          <div className="grid-2">
            <div className="card">
              <div className="card-header">
                <div>
                  <h3 className="card-title">Model Error Comparison (MAE &amp; RMSE)</h3>
                  <p className="card-subtitle">Lower is better · Run {latestRunId}</p>
                </div>
              </div>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={errorBarData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                    <XAxis dataKey="model" tick={{ fontSize: 12 }} />
                    <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => formatLiters(v)} />
                    <Legend />
                    <Bar dataKey="Val RMSE" fill="#0369a1" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Test RMSE" fill="#0284c7" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Test MAE" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <div>
                  <h3 className="card-title">Coefficient of Determination (R²)</h3>
                  <p className="card-subtitle">Higher is better (max 1.0)</p>
                </div>
              </div>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={r2BarData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                    <XAxis dataKey="model" tick={{ fontSize: 12 }} />
                    <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="Val R²" fill="#0284c7" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Test R²" fill="#047857" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Actual vs Predicted (Held-Out Chronological Test Set)</h3>
                <p className="card-subtitle">
                  {avp ? `Model: ${avp.selected_model} · Window: ${avp.test_date_range}` : ''}
                </p>
              </div>
              <select
                value={zoneId}
                onChange={(e) => setZoneId(e.target.value)}
                style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #d6e4f0' }}
              >
                <option value="all">All Zones (City Total)</option>
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.zone_code} — {z.zone_type}
                  </option>
                ))}
              </select>
            </div>
            <div className="chart-box-tall">
              {avp?.points?.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={avp.points}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={25} />
                    <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => formatLiters(v)} />
                    <Legend />
                    <Line type="monotone" dataKey="actual" name="Actual" stroke="#0b3c5d" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="predicted" name="Selected Model" stroke="#0ea5e9" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="baseline_predicted" name="Baseline (7d Avg)" stroke="#94a3b8" strokeWidth={1.5} strokeDasharray="4 4" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="empty-state">No test comparison points available.</div>
              )}
            </div>
          </div>

          {importanceData.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Top Feature Importances ({selectedEval.model_name})</h3>
              </div>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={importanceData} layout="vertical" margin={{ left: 110 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="feature" width={160} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="importance" fill="#0369a1" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
