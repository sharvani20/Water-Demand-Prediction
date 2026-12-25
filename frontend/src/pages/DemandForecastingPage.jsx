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
import { CalendarClock } from 'lucide-react';
import { api, formatLiters } from '../api';
import PriorityBadge from '../components/PriorityBadge';
import SyntheticDataNotice from '../components/SyntheticDataNotice';

export default function DemandForecastingPage({ activeCity }) {
  const [zones, setZones] = useState([]);
  const [zoneId, setZoneId] = useState('all');
  const [horizon, setHorizon] = useState('7');
  const [tempInput, setTempInput] = useState('');
  const [rainInput, setRainInput] = useState('');
  const [weatherNote, setWeatherNote] = useState('');
  const [results, setResults] = useState([]);
  const [recentHistory, setRecentHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeCity) return;
    api.get(`/api/zones?city_id=${activeCity.id}`).then(setZones).catch(() => setZones([]));
    api.get(`/api/forecasts?city_id=${activeCity.id}&limit=70`).then(setResults).catch(() => setResults([]));
    setZoneId('all');
  }, [activeCity]);

  useEffect(() => {
    if (!activeCity) return;
    const zq = zoneId !== 'all' ? `&zone_id=${zoneId}` : '';
    api
      .get(`/api/datasets/history?city_id=${activeCity.id}${zq}&limit=150`)
      .then((rows) => {
        const byDate = {};
        rows.forEach((r) => {
          byDate[r.date] = (byDate[r.date] || 0) + Number(r.consumption_liters);
        });
        const sorted = Object.entries(byDate)
          .sort((a, b) => a[0].localeCompare(b[0]))
          .slice(-21)
          .map(([date, actual]) => ({ date, actual: Math.round(actual), predicted: null }));
        setRecentHistory(sorted);
      })
      .catch(() => setRecentHistory([]));
  }, [activeCity, zoneId]);

  if (!activeCity) {
    return <div className="card empty-state">Select a city to generate water demand forecasts.</div>;
  }

  const handleForecast = async () => {
    setLoading(true);
    setError('');
    try {
      const endpoint = horizon === '1' ? '/api/forecasts/next-day' : '/api/forecasts/next-7-days';
      const body =
        horizon === '1'
          ? {
              city_id: activeCity.id,
              zone_id: zoneId === 'all' ? null : Number(zoneId),
              temperature_c: tempInput !== '' ? Number(tempInput) : null,
              rainfall_mm: rainInput !== '' ? Number(rainInput) : null,
              weather_assumption_note: weatherNote || null,
            }
          : {
              city_id: activeCity.id,
              zone_id: zoneId === 'all' ? null : Number(zoneId),
              default_temperature_c: tempInput !== '' ? Number(tempInput) : null,
              default_rainfall_mm: rainInput !== '' ? Number(rainInput) : null,
              weather_assumption_note: weatherNote || null,
            };
      const preds = await api.post(endpoint, body);
      setResults(preds);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Combine recent historical actuals + latest forecast batch by date for chart
  const fcByDate = {};
  results.forEach((f) => {
    if (zoneId !== 'all' && String(f.zone_id) !== String(zoneId)) return;
    fcByDate[f.forecast_date] = (fcByDate[f.forecast_date] || 0) + Number(f.predicted_liters);
  });
  const forecastPoints = Object.entries(fcByDate)
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([date, predicted]) => ({ date, actual: null, predicted: Math.round(predicted) }));
  const combinedChart = [...recentHistory, ...forecastPoints];

  const zoneNextDayMap = {};
  results.forEach((f) => {
    if (f.horizon_days === 1 && !zoneNextDayMap[f.zone_code]) {
      zoneNextDayMap[f.zone_code] = f.predicted_liters;
    }
  });
  const barData = Object.entries(zoneNextDayMap).map(([zone_code, predicted_liters]) => ({
    zone_code,
    predicted_liters: Math.round(predicted_liters),
  }));

  return (
    <div>
      <SyntheticDataNotice city={activeCity} />

      <div className="banner banner-info">
        <div>
          <strong>Future Weather Inputs:</strong> Future actual consumption is{' '}
          <strong>never</strong> used. For multi-day horizons, the model feeds only its own prior
          predictions recursively. Leave weather fields blank to automatically assume the recent
          7-day historical average weather (explicitly labelled on each forecast row).
        </div>
      </div>

      {error && <div className="banner banner-danger">{error}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Generate Water Demand Forecast — {activeCity.name}</h3>
          </div>
        </div>
        <div className="form-grid">
          <div className="form-field">
            <label>Target Zone</label>
            <select value={zoneId} onChange={(e) => setZoneId(e.target.value)}>
              <option value="all">All Zones in City</option>
              {zones.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.zone_code} — {z.zone_type} (P{z.priority_level})
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label>Forecast Horizon</label>
            <select value={horizon} onChange={(e) => setHorizon(e.target.value)}>
              <option value="1">Next Day (1 day)</option>
              <option value="7">Next 7 Days (Recursive)</option>
            </select>
          </div>
          <div className="form-field">
            <label>Forecast Temp (°C, optional)</label>
            <input
              type="number"
              step={0.1}
              placeholder="Auto: recent 7d avg"
              value={tempInput}
              onChange={(e) => setTempInput(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label>Forecast Rainfall (mm, optional)</label>
            <input
              type="number"
              min={0}
              step={0.1}
              placeholder="Auto: recent 7d avg"
              value={rainInput}
              onChange={(e) => setRainInput(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label>Weather Source Note</label>
            <input
              placeholder="e.g., IMD 7-day forecast"
              value={weatherNote}
              onChange={(e) => setWeatherNote(e.target.value)}
            />
          </div>
          <div>
            <button className="btn btn-primary" onClick={handleForecast} disabled={loading}>
              <CalendarClock size={15} />
              {loading ? 'Forecasting...' : 'Generate Forecast'}
            </button>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent History vs Forecasted Demand</h3>
          </div>
          <div className="chart-box">
            {combinedChart.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={combinedChart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={22} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [formatLiters(v), '']} />
                  <Legend />
                  <Line type="monotone" dataKey="actual" name="Historical Actual" stroke="#0369a1" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="predicted" name="Forecasted Demand" stroke="#0d9488" strokeWidth={2.5} strokeDasharray="5 4" dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">Generate a forecast to visualize predictions.</div>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Next-Day Predicted Demand by Zone</h3>
          </div>
          <div className="chart-box">
            {barData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={barData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                  <XAxis dataKey="zone_code" tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v) => [formatLiters(v), 'Predicted']} />
                  <Bar dataKey="predicted_liters" name="Predicted (L)" fill="#0284c7" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">Run a forecast to compare zones.</div>
            )}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Forecast Output Table ({results.length} rows)</h3>
        </div>
        <div className="table-wrap" style={{ maxHeight: 340, overflowY: 'auto' }}>
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Horizon</th>
                <th>Zone</th>
                <th>Type</th>
                <th>Priority</th>
                <th className="num">Predicted Demand</th>
                <th>Model</th>
                <th>Assumed Weather</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {results.map((f) => (
                <tr key={f.id}>
                  <td>{f.forecast_date}</td>
                  <td>Day +{f.horizon_days}</td>
                  <td><strong>{f.zone_code}</strong></td>
                  <td>{f.zone_type}</td>
                  <td><PriorityBadge level={f.priority_level} /></td>
                  <td className="num"><strong>{formatLiters(f.predicted_liters)}</strong></td>
                  <td>{f.model_name}</td>
                  <td>{f.assumed_temperature_c}°C / {f.assumed_rainfall_mm} mm</td>
                  <td style={{ fontSize: 12 }}>{f.weather_source}</td>
                </tr>
              ))}
              {results.length === 0 && (
                <tr><td colSpan={9} className="empty-state">No forecasts generated yet for this city.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
