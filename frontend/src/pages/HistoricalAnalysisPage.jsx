import React, { useEffect, useMemo, useState } from 'react';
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
import { api, formatLiters } from '../api';
import SyntheticDataNotice from '../components/SyntheticDataNotice';

export default function HistoricalAnalysisPage({ activeCity }) {
  const [zones, setZones] = useState([]);
  const [selectedZone, setSelectedZone] = useState('all');
  const [limit, setLimit] = useState(500);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!activeCity) return;
    api.get(`/api/zones?city_id=${activeCity.id}`).then(setZones).catch(() => setZones([]));
    setSelectedZone('all');
  }, [activeCity]);

  useEffect(() => {
    if (!activeCity) return;
    setLoading(true);
    const zq = selectedZone !== 'all' ? `&zone_id=${selectedZone}` : '';
    api
      .get(`/api/datasets/history?city_id=${activeCity.id}${zq}&limit=${limit}`)
      .then(setRecords)
      .catch(() => setRecords([]))
      .finally(() => setLoading(false));
  }, [activeCity, selectedZone, limit]);

  const dailySeries = useMemo(() => {
    const map = {};
    records.forEach((r) => {
      if (!map[r.date]) {
        map[r.date] = { date: r.date, consumption_liters: 0, tempSum: 0, rainSum: 0, count: 0 };
      }
      map[r.date].consumption_liters += Number(r.consumption_liters);
      map[r.date].tempSum += Number(r.temperature_c);
      map[r.date].rainSum += Number(r.rainfall_mm);
      map[r.date].count += 1;
    });
    return Object.values(map)
      .sort((a, b) => a.date.localeCompare(b.date))
      .map((d) => ({
        date: d.date,
        consumption_liters: Math.round(d.consumption_liters),
        temperature_c: Number((d.tempSum / d.count).toFixed(1)),
        rainfall_mm: Number((d.rainSum / d.count).toFixed(1)),
      }));
  }, [records]);

  if (!activeCity) {
    return <div className="card empty-state">Select a city to inspect historical water consumption.</div>;
  }

  return (
    <div>
      <SyntheticDataNotice city={activeCity} />

      <div className="card">
        <div className="form-grid">
          <div className="form-field">
            <label>Filter by Zone</label>
            <select value={selectedZone} onChange={(e) => setSelectedZone(e.target.value)}>
              <option value="all">All Zones (City Total)</option>
              {zones.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.zone_code} — {z.zone_type} (P{z.priority_level})
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label>Records Loaded</label>
            <select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
              <option value={250}>Recent 250 rows</option>
              <option value={500}>Recent 500 rows</option>
              <option value={1500}>Recent 1,500 rows</option>
              <option value={5000}>Up to 5,000 rows</option>
            </select>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Historical Water Consumption Trend</h3>
            <p className="card-subtitle">
              {selectedZone === 'all' ? 'Summed across all zones' : 'Selected zone'} ({dailySeries.length} days shown)
            </p>
          </div>
        </div>
        <div className="chart-box-tall">
          {loading ? (
            <div className="empty-state">Loading chart...</div>
          ) : dailySeries.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dailySeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={28} />
                <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [formatLiters(v), 'Consumption']} />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="consumption_liters"
                  name="Consumption (L)"
                  stroke="#0284c7"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="empty-state">No historical data available.</div>
          )}
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Temperature (°C) Over Time</h3>
          </div>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dailySeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={30} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="temperature_c" name="Temp (°C)" stroke="#d97706" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Rainfall (mm) Over Time</h3>
          </div>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailySeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2edf6" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={30} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="rainfall_mm" name="Rainfall (mm)" fill="#0d9488" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
