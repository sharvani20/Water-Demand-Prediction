import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { Building2, MapPin, Droplets, BrainCircuit, Scale, Users } from 'lucide-react';
import { api, formatCompactLiters, formatLiters } from '../api';
import SummaryCard from '../components/SummaryCard';
import PriorityBadge from '../components/PriorityBadge';
import ShortageBanner from '../components/ShortageBanner';
import SyntheticDataNotice from '../components/SyntheticDataNotice';

export default function OverviewPage({ activeCity, onNavigate }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    setError('');
    const qs = activeCity ? `?city_id=${activeCity.id}` : '';
    api
      .get(`/api/overview${qs}`)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [activeCity]);

  if (loading && !data) {
    return <div className="card">Loading overview metrics...</div>;
  }
  if (error) {
    return <div className="banner banner-danger">{error}</div>;
  }
  if (!data || !data.active_city) {
    return (
      <div className="card empty-state">
        <h3>No cities configured yet</h3>
        <p>Register a city or upload a CSV dataset to start predicting water demand and optimizing allocation.</p>
        <div className="btn-row" style={{ justifyContent: 'center', marginTop: 12 }}>
          <button className="btn btn-primary" onClick={() => onNavigate('cities')}>
            Register City
          </button>
          <button className="btn btn-secondary" onClick={() => onNavigate('upload')}>
            Upload CSV Dataset
          </button>
        </div>
      </div>
    );
  }

  return (
    <div>
      <SyntheticDataNotice city={data.active_city} />

      {data.latest_allocation?.shortage_warning && (
        <ShortageBanner
          warning={data.latest_allocation.shortage_warning}
          feasible={data.latest_allocation.min_requirements_feasible}
        />
      )}

      <div className="grid-cards">
        <SummaryCard
          label="Registered Cities"
          value={data.cities_count}
          hint={`Active: ${data.active_city.name}`}
          icon={Building2}
        />
        <SummaryCard
          label="Distribution Zones"
          value={data.zones_count}
          hint={`${data.total_population.toLocaleString()} total population`}
          icon={MapPin}
          accent="teal"
        />
        <SummaryCard
          label="Avg Daily Demand (30d)"
          value={formatCompactLiters(data.avg_daily_city_demand)}
          hint={`${data.consumption_records.toLocaleString()} historical records`}
          icon={Droplets}
        />
        <SummaryCard
          label="Selected ML Model"
          value={data.latest_model ? data.latest_model.model_name : 'Not trained'}
          hint={
            data.latest_model
              ? `Val RMSE: ${Math.round(data.latest_model.val_rmse).toLocaleString()} L · R²: ${data.latest_model.val_r2}`
              : 'Train models on Historical Data'
          }
          icon={BrainCircuit}
          accent={data.latest_model ? 'green' : 'amber'}
        />
        <SummaryCard
          label="Latest Forecast Demand"
          value={
            data.latest_forecast_total > 0
              ? formatCompactLiters(data.latest_forecast_total)
              : 'No forecast'
          }
          hint={data.latest_forecast_date ? `Target date: ${data.latest_forecast_date}` : 'Generate forecast'}
          icon={Users}
        />
        <SummaryCard
          label="Optimization Gain"
          value={
            data.latest_allocation
              ? `${data.latest_allocation.improvement_percent.toFixed(1)}%`
              : '—'
          }
          hint={
            data.latest_allocation
              ? 'Weighted unmet reduction vs proportional'
              : 'Run allocation optimizer'
          }
          icon={Scale}
          accent="green"
        />
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Recent 30-Day City Water Consumption</h3>
              <p className="card-subtitle">{data.date_range || 'No dates available'}</p>
            </div>
            <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('history')}>
              Explore History
            </button>
          </div>
          <div className="chart-box">
            {data.recent_trend.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.recent_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={25} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [formatLiters(v), 'Total Demand']} />
                  <Line
                    type="monotone"
                    dataKey="consumption_liters"
                    stroke="#0284c7"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">No historical consumption data uploaded yet.</div>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Average Daily Demand by Zone</h3>
              <p className="card-subtitle">All zones in {data.active_city.name}</p>
            </div>
            <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('zones')}>
              Manage Zones
            </button>
          </div>
          <div className="chart-box">
            {data.zone_breakdown.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.zone_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                  <XAxis dataKey="zone_code" tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [formatLiters(v), 'Avg Daily Consumption']} />
                  <Legend />
                  <Bar dataKey="avg_consumption" name="Avg Daily (L)" fill="#0369a1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">No zones registered yet.</div>
            )}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Zone Overview &amp; Priority Hierarchy</h3>
            <p className="card-subtitle">Higher priority zones are protected first during water shortages</p>
          </div>
          <button className="btn btn-primary btn-sm" onClick={() => onNavigate('allocation')}>
            Optimize Allocation
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Zone ID</th>
                <th>Type</th>
                <th>Priority</th>
                <th className="num">Population</th>
                <th className="num">Avg Daily Consumption</th>
              </tr>
            </thead>
            <tbody>
              {data.zone_breakdown.map((z) => (
                <tr key={z.zone_id}>
                  <td><strong>{z.zone_code}</strong></td>
                  <td>{z.zone_type}</td>
                  <td><PriorityBadge level={z.priority_level} /></td>
                  <td className="num">{z.population.toLocaleString()}</td>
                  <td className="num">{formatLiters(z.avg_consumption)}</td>
                </tr>
              ))}
              {data.zone_breakdown.length === 0 && (
                <tr><td colSpan={5} className="empty-state">No zones found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
