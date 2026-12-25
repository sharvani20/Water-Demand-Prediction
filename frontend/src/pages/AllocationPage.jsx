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
import { Scale, Droplets, AlertTriangle, TrendingUp } from 'lucide-react';
import { api, formatCompactLiters, formatLiters } from '../api';
import SummaryCard from '../components/SummaryCard';
import PriorityBadge from '../components/PriorityBadge';
import ShortageBanner from '../components/ShortageBanner';

export default function AllocationPage({ activeCity }) {
  const [baseline, setBaseline] = useState(null);
  const [supply, setSupply] = useState('');
  const [label, setLabel] = useState('Priority-Aware Allocation');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeCity) return;
    setError('');
    setResult(null);
    api
      .get(`/api/allocations/baseline-demands?city_id=${activeCity.id}`)
      .then((b) => {
        setBaseline(b);
        // Default input to 80% of predicted demand so priority optimization is immediately visible
        setSupply(String(Math.round(b.total_predicted_demand * 0.8)));
      })
      .catch((e) => setError(e.message));
    api
      .get(`/api/allocations?city_id=${activeCity.id}&limit=1`)
      .then((runs) => {
        if (runs.length > 0) setResult(runs[0]);
      })
      .catch(() => {});
  }, [activeCity]);

  if (!activeCity) {
    return <div className="card empty-state">Select a city to run priority-aware water allocation.</div>;
  }

  const handleOptimize = async () => {
    if (supply === '' || Number(supply) < 0) {
      setError('Enter a valid non-negative available water supply in liters.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await api.post('/api/allocations/optimize', {
        city_id: activeCity.id,
        total_available_supply: Number(supply),
        label: label || 'Priority-Aware Allocation',
        use_latest_forecast: true,
        save_result: true,
      });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const chartData = result
    ? result.results.map((r) => ({
        zone: `${r.zone_code} (P${r.priority_level})`,
        Demand: Math.round(r.predicted_demand),
        Optimized: Math.round(r.allocated_liters),
        Proportional: Math.round(r.proportional_allocated),
      }))
    : [];

  return (
    <div>
      {error && <div className="banner banner-danger">{error}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Priority-Aware Water Allocation Optimizer (SciPy LP · HiGHS)</h3>
            <p className="card-subtitle">
              Minimizes weighted unmet demand Σ wᵢ(dᵢ − xᵢ) where wᵢ = priority². Respects demand caps &amp; minimum essential thresholds when feasible.
            </p>
          </div>
        </div>
        <div className="form-grid">
          <div className="form-field">
            <label>Total Available Water Supply (Liters)</label>
            <input
              type="number"
              min={0}
              value={supply}
              onChange={(e) => setSupply(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label>Run Label</label>
            <input value={label} onChange={(e) => setLabel(e.target.value)} />
          </div>
          <div className="form-field">
            <label>Predicted Total Demand</label>
            <input
              type="text"
              disabled
              value={baseline ? formatLiters(baseline.total_predicted_demand) : 'Loading...'}
            />
          </div>
          <div>
            <button className="btn btn-primary" onClick={handleOptimize} disabled={loading}>
              <Scale size={15} />
              {loading ? 'Optimizing...' : 'Run LP Optimization'}
            </button>
          </div>
        </div>
        {baseline && (
          <div className="btn-row" style={{ marginTop: 12 }}>
            <span style={{ fontSize: 12, color: '#4a647c', fontWeight: 600 }}>Quick Supply Presets:</span>
            {[1, 0.9, 0.75, 0.5, 0.25, 0].map((frac) => (
              <button
                key={frac}
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSupply(String(Math.round(baseline.total_predicted_demand * frac)))}
              >
                {Math.round(frac * 100)}%
              </button>
            ))}
          </div>
        )}
      </div>

      {result && (
        <>
          <ShortageBanner
            warning={result.shortage_warning}
            feasible={result.min_requirements_feasible}
          />

          <div className="grid-cards">
            <SummaryCard
              label="Total Available Supply"
              value={formatCompactLiters(result.total_available_supply)}
              hint={`Solver: ${result.solver_status}`}
              icon={Droplets}
            />
            <SummaryCard
              label="Total Predicted Demand"
              value={formatCompactLiters(result.total_predicted_demand)}
              hint={`Allocated: ${formatCompactLiters(result.total_allocated)}`}
              icon={Scale}
              accent="teal"
            />
            <SummaryCard
              label="Unmet Demand"
              value={formatCompactLiters(result.total_unmet_demand)}
              hint={`Remaining Supply: ${formatCompactLiters(result.remaining_supply)}`}
              icon={AlertTriangle}
              accent={result.total_unmet_demand > 0 ? 'amber' : 'green'}
            />
            <SummaryCard
              label="Optimization Improvement"
              value={`${result.improvement_percent.toFixed(1)}%`}
              hint="Reduction in priority-weighted unmet demand vs proportional"
              icon={TrendingUp}
              accent="green"
            />
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Demand vs Optimized vs Proportional Allocation</h3>
                <p className="card-subtitle">
                  Weighted Unmet Demand — Optimized: {Math.round(result.weighted_unmet_optimized).toLocaleString()} | Proportional:{' '}
                  {Math.round(result.weighted_unmet_proportional).toLocaleString()}
                </p>
              </div>
            </div>
            <div className="chart-box-tall">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                  <XAxis dataKey="zone" tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => formatLiters(v)} />
                  <Legend />
                  <Bar dataKey="Demand" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Optimized" fill="#0284c7" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Proportional" fill="#d97706" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Zone-by-Zone Allocation Breakdown</h3>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Zone</th>
                    <th>Type</th>
                    <th>Priority</th>
                    <th className="num">Predicted Demand</th>
                    <th className="num">Min Essential</th>
                    <th className="num">Optimized Alloc</th>
                    <th className="num">Unmet Demand</th>
                    <th style={{ minWidth: 120 }}>Allocation %</th>
                    <th className="num">Proportional Alloc</th>
                  </tr>
                </thead>
                <tbody>
                  {result.results.map((r) => {
                    const fillClass = r.allocation_pct >= 90 ? 'high' : r.allocation_pct >= 50 ? 'mid' : 'low';
                    return (
                      <tr key={r.zone_id}>
                        <td><strong>{r.zone_code}</strong></td>
                        <td>{r.zone_type}</td>
                        <td><PriorityBadge level={r.priority_level} /></td>
                        <td className="num">{formatLiters(r.predicted_demand)}</td>
                        <td className="num">{formatLiters(r.min_essential_required)}</td>
                        <td className="num"><strong>{formatLiters(r.allocated_liters)}</strong></td>
                        <td className="num">{formatLiters(r.unmet_demand)}</td>
                        <td>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                            <div className="progress-track">
                              <div className={`progress-fill ${fillClass}`} style={{ width: `${Math.min(100, r.allocation_pct)}%` }} />
                            </div>
                            <span style={{ fontSize: 12, fontWeight: 600, minWidth: 42 }}>
                              {r.allocation_pct.toFixed(0)}%
                            </span>
                          </div>
                        </td>
                        <td className="num">{formatLiters(r.proportional_allocated)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
