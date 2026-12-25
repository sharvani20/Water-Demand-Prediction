import React, { useState } from 'react';
import { Trash2, PlusCircle } from 'lucide-react';
import { api } from '../api';

export default function CityManagementPage({ cities, activeCity, onSelectCity, onRefreshCities }) {
  const [form, setForm] = useState({
    name: '',
    region: '',
    country: '',
    description: '',
    is_synthetic: true,
  });
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) return;
    setSubmitting(true);
    setMessage(null);
    try {
      const created = await api.post('/api/cities', form);
      setForm({ name: '', region: '', country: '', description: '', is_synthetic: true });
      await onRefreshCities(created.id);
      setMessage({ type: 'success', text: `City "${created.name}" registered successfully.` });
    } catch (err) {
      setMessage({ type: 'danger', text: err.message });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (city) => {
    if (!window.confirm(`Delete city "${city.name}" and all its zones, data, and results?`)) return;
    setMessage(null);
    try {
      await api.del(`/api/cities/${city.id}`);
      await onRefreshCities();
      setMessage({ type: 'info', text: `City "${city.name}" deleted.` });
    } catch (err) {
      setMessage({ type: 'danger', text: err.message });
    }
  };

  return (
    <div>
      {message && <div className={`banner banner-${message.type}`}>{message.text}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Register a New City</h3>
            <p className="card-subtitle">
              System is fully configurable for any city — no city names or values are hardcoded.
            </p>
          </div>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-field">
              <label>City Name *</label>
              <input
                required
                placeholder="e.g., HarborView"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </div>
            <div className="form-field">
              <label>Region / State</label>
              <input
                placeholder="Optional"
                value={form.region}
                onChange={(e) => setForm({ ...form, region: e.target.value })}
              />
            </div>
            <div className="form-field">
              <label>Country</label>
              <input
                placeholder="Optional"
                value={form.country}
                onChange={(e) => setForm({ ...form, country: e.target.value })}
              />
            </div>
            <div className="form-field">
              <label>Data Source Label</label>
              <select
                value={form.is_synthetic ? 'true' : 'false'}
                onChange={(e) => setForm({ ...form, is_synthetic: e.target.value === 'true' })}
              >
                <option value="true">Synthetic / Demo Data</option>
                <option value="false">Real Municipal Data</option>
              </select>
            </div>
          </div>
          <div className="form-field" style={{ marginTop: 12 }}>
            <label>Description</label>
            <input
              placeholder="Optional notes about water network or dataset source"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div style={{ marginTop: 14 }}>
            <button className="btn btn-primary" type="submit" disabled={submitting}>
              <PlusCircle size={15} />
              {submitting ? 'Registering...' : 'Register City'}
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Registered Cities ({cities.length})</h3>
            <p className="card-subtitle">Select a city as active context for forecasting and optimization</p>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>City</th>
                <th>Region / Country</th>
                <th>Data Label</th>
                <th className="num">Zones</th>
                <th className="num">Consumption Rows</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {cities.map((c) => (
                <tr key={c.id}>
                  <td>
                    <strong>{c.name}</strong>
                    {activeCity?.id === c.id && (
                      <span className="badge badge-selected" style={{ marginLeft: 8 }}>Active</span>
                    )}
                    {c.description && (
                      <div style={{ fontSize: 11, color: '#70889e' }}>{c.description}</div>
                    )}
                  </td>
                  <td>{[c.region, c.country].filter(Boolean).join(', ') || '—'}</td>
                  <td>
                    <span className={`badge ${c.is_synthetic ? 'badge-synthetic' : 'badge-selected'}`}>
                      {c.is_synthetic ? 'Synthetic' : 'Real Data'}
                    </span>
                  </td>
                  <td className="num">{c.zone_count}</td>
                  <td className="num">{c.record_count.toLocaleString()}</td>
                  <td>
                    <div className="btn-row">
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => onSelectCity(c.id)}
                        disabled={activeCity?.id === c.id}
                      >
                        Set Active
                      </button>
                      <button className="btn btn-danger btn-sm" onClick={() => handleDelete(c)}>
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {cities.length === 0 && (
                <tr><td colSpan={6} className="empty-state">No cities registered yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
