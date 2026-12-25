import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { SlidersHorizontal } from 'lucide-react';
import { api, formatCompactLiters, formatLiters } from '../api';
import PriorityBadge from '../components/PriorityBadge';
import ShortageBanner from '../components/ShortageBanner';

export default function ScenarioSimulationPage({ activeCity }) {
  const [baselineSupply, setBaselineSupply] = useState('');
  const [customSupply, setCustomSupply] = useState('');
  const [scenarios, setScenarios] = useState([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeCity) return;
    setError('');
    api
      .get(`/api/allocations/baseline-demands?city_id=${activeCity.id}`)
      .then((b) => {
        setBaselineSupply(String(Math.round(b.total_predicted_demand)));
      })
      .catch(() => {});
    api
      .get(`/api/simulations?city_id=${activeCity.id}&limit=10`)
      .then((list) => {
        setScenarios(list.slice(0, 5));
        setSelectedIdx(0);
      })
      .catch(() => setScenarios([]));
  }, [activeCity]);

  if (!activeCity) {
    return <div className="card empty-state">Select a city to run shortage scenario simulations.</div>;
  }

  const handleRun = async () => {
    setLoading(true);
    setError('');
    try {
      const payload = {
        city_id: activeCity.id,
        baseline_supply: baselineSupply !== '' ? Number(baselineSupply) : null,
        custom_supply: customSupply !== '' ? Number(customSupply) : null,
        include_standard_scenarios: true,
        scenario_label: customSupply !== '' ? `Custom Supply (${Number(customSupply).toLocaleString()} L)` : null,
        save_results: true,
      };
      const res = await api.post('/api/simulations/run', payload);
      setScenarios(res);
      setSelectedIdx(0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const activeScenario = scenarios[selectedIdx] || null;
  const compareChart = scenarios.map((s) => ({
    name: s.scenario_name.replace(' Water Shortage', ''),
    Supply: Math.round(s.available_supply),
    Allocated: Math.round(s.total_allocated),
    Unmet: Math.round(s.total_unmet),
  }));

  return (
    <div>
      {error && <div className="banner banner-danger">{error}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Water Shortage Scenario Simulation — {activeCity.name}</h3>
            <p className="card-subtitle">
              Dynamically simulates Normal (100%), 10%, 25%, 50% shortages, and an optional custom supply
            </p>
          </div>
        </div>
        <div className="form-grid">
          <div className="form-field">
            <label>Baseline Supply (Liters)</label>
            <input
              type="number"
              min={0}
              value={baselineSupply}
              onChange={(e) => setBaselineSupply(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label>Custom Water Availability (optional, L)</label>
            <input
              type="number"
              min={0}
              placeholder="e.g., 650000"
              value={customSupply}
              onChange={(e) => setCustomSupply(e.target.value)}
            />
          </div>
          <div>
            <button className="btn btn-primary" onClick={handleRun} disabled={loading}>
              <SlidersHorizontal size={15} />
              {loading ? 'Simulating...' : 'Run All Scenarios'}
            </button>
          </div>
        </div>
      </div>

      {scenarios.length > 0 && (
        <>
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Scenario Comparison: Supply vs Allocated vs Unmet Demand</h3>
            </div>
            <div className="chart-box-tall">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={compareChart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => formatLiters(v)} />
                  <Legend />
                  <Bar dataKey="Supply" fill="#0369a1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Allocated" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Unmet" fill="#dc2626" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Inspect Zone Impact by Scenario</h3>
            </div>
            <div className="scenario-pills">
              {scenarios.map((s, idx) => (
                <button
                  key={s.id}
                  type="button"
                  className={`pill ${idx === selectedIdx ? 'active' : ''}`}
                  onClick={() => setSelectedIdx(idx)}
                >
                  {s.scenario_name} ({formatCompactLiters(s.available_supply)})
                </button>
              ))}
            </div>

            {activeScenario && (
              <>
                <ShortageBanner
                  warning={activeScenario.shortage_warning}
                  feasible={activeScenario.min_requirements_feasible}
                />
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Zone</th>
                        <th>Type</th>
                        <th>Priority</th>
                        <th className="num">Demand</th>
                        <th className="num">Allocated</th>
                        <th className="num">Unmet</th>
                        <th className="num">Allocation %</th>
                        <th className="num">Proportional %</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeScenario.zone_breakdown.map((z) => (
                        <tr key={z.zone_id}>
                          <td><strong>{z.zone_code}</strong></td>
                          <td>{z.zone_type}</td>
                          <td><PriorityBadge level={z.priority_level} /></td>
                          <td className="num">{formatLiters(z.predicted_demand)}</td>
                          <td className="num"><strong>{formatLiters(z.allocated_liters)}</strong></td>
                          <td className="num">{formatLiters(z.unmet_demand)}</td>
                          <td className="num"><strong>{z.allocation_pct.toFixed(1)}%</strong></td>
                          <td className="num">{z.proportional_pct.toFixed(1)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}
