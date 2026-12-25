import React, { useEffect, useState } from 'react';
import { PlusCircle, Trash2, Save } from 'lucide-react';
import { api, formatLiters } from '../api';
import PriorityBadge from '../components/PriorityBadge';

const ZONE_TYPES = ['Hospital', 'School', 'Residential', 'Commercial', 'Industrial'];
const DEFAULT_PRIORITY = {
  Hospital: 5,
  School: 4,
  Residential: 3,
  Commercial: 2,
  Industrial: 1,
};

export default function ZoneManagementPage({ activeCity, onRefreshCities }) {
  const [zones, setZones] = useState([]);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  const [edits, setEdits] = useState({});
  const [form, setForm] = useState({
    zone_code: '',
    zone_name: '',
    zone_type: 'Residential',
    population: 3000,
    priority_level: 3,
    min_essential_ratio: 0.5,
  });

  const loadZones = async () => {
    if (!activeCity) return;
    setLoading(true);
    try {
      const list = await api.get(`/api/zones?city_id=${activeCity.id}`);
      setZones(list);
      const initEdits = {};
      list.forEach((z) => {
        initEdits[z.id] = {
          priority_level: z.priority_level,
          min_essential_ratio: z.min_essential_ratio,
        };
      });
      setEdits(initEdits);
    } catch (err) {
      setMessage({ type: 'danger', text: err.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadZones();
  }, [activeCity]);

  if (!activeCity) {
    return <div className="card empty-state">Please register and select a city first.</div>;
  }

  const handleCreate = async (e) => {
    e.preventDefault();
    setMessage(null);
    try {
      await api.post('/api/zones', {
        city_id: activeCity.id,
        zone_code: form.zone_code,
        zone_name: form.zone_name || null,
        zone_type: form.zone_type,
        population: Number(form.population),
        priority_level: Number(form.priority_level),
        min_essential_ratio: Number(form.min_essential_ratio),
      });
      setForm({
        zone_code: '',
        zone_name: '',
        zone_type: 'Residential',
        population: 3000,
        priority_level: 3,
        min_essential_ratio: 0.5,
      });
      await loadZones();
      onRefreshCities(activeCity.id);
      setMessage({ type: 'success', text: 'Zone registered successfully.' });
    } catch (err) {
      setMessage({ type: 'danger', text: err.message });
    }
  };

  const handleSavePriority = async (zoneId) => {
    const edit = edits[zoneId];
    if (!edit) return;
    setMessage(null);
    try {
      await api.patch(`/api/zones/${zoneId}/priority`, {
        priority_level: Number(edit.priority_level),
        min_essential_ratio: Number(edit.min_essential_ratio),
      });
      await loadZones();
      setMessage({ type: 'success', text: 'Zone priority and minimum essential ratio updated.' });
    } catch (err) {
      setMessage({ type: 'danger', text: err.message });
    }
  };

  const handleDelete = async (zone) => {
    if (!window.confirm(`Delete zone ${zone.zone_code} and its historical records?`)) return;
    try {
      await api.del(`/api/zones/${zone.id}`);
      await loadZones();
      onRefreshCities(activeCity.id);
      setMessage({ type: 'info', text: `Zone ${zone.zone_code} removed.` });
    } catch (err) {
      setMessage({ type: 'danger', text: err.message });
    }
  };

  return (
    <div>
      {message && <div className={`banner banner-${message.type}`}>{message.text}</div>}

      <div className="banner banner-info">
        <div>
          <strong>Default Priority Levels:</strong> Hospital = <strong>5</strong>, School ={' '}
          <strong>4</strong>, Residential = <strong>3</strong>, Commercial = <strong>2</strong>,
          Industrial = <strong>1</strong>. Administrators can customize any zone&apos;s priority and
          minimum essential fraction below.
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Register Zone in {activeCity.name}</h3>
          </div>
        </div>
        <form onSubmit={handleCreate}>
          <div className="form-grid">
            <div className="form-field">
              <label>Zone ID / Code *</label>
              <input
                required
                placeholder="e.g., Z06"
                value={form.zone_code}
                onChange={(e) => setForm({ ...form, zone_code: e.target.value })}
              />
            </div>
            <div className="form-field">
              <label>Zone Label</label>
              <input
                placeholder="Optional name"
                value={form.zone_name}
                onChange={(e) => setForm({ ...form, zone_name: e.target.value })}
              />
            </div>
            <div className="form-field">
              <label>Zone Type *</label>
              <select
                value={form.zone_type}
                onChange={(e) => {
                  const zt = e.target.value;
                  setForm({ ...form, zone_type: zt, priority_level: DEFAULT_PRIORITY[zt] || 3 });
                }}
              >
                {ZONE_TYPES.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>Population *</label>
              <input
                type="number"
                min={0}
                required
                value={form.population}
                onChange={(e) => setForm({ ...form, population: e.target.value })}
              />
            </div>
            <div className="form-field">
              <label>Priority (1–5)</label>
              <select
                value={form.priority_level}
                onChange={(e) => setForm({ ...form, priority_level: Number(e.target.value) })}
              >
                {[5, 4, 3, 2, 1].map((p) => (
                  <option key={p} value={p}>{p}</option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>Min Essential Ratio (0–1)</label>
              <input
                type="number"
                min={0}
                max={1}
                step={0.05}
                value={form.min_essential_ratio}
                onChange={(e) => setForm({ ...form, min_essential_ratio: e.target.value })}
              />
            </div>
          </div>
          <div style={{ marginTop: 14 }}>
            <button className="btn btn-primary" type="submit">
              <PlusCircle size={15} />
              Add Zone
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Distribution Zones — {activeCity.name} ({zones.length})</h3>
            <p className="card-subtitle">Edit priority levels or minimum essential fractions directly</p>
          </div>
        </div>
        {loading ? (
          <div className="empty-state">Loading zones...</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Zone ID</th>
                  <th>Type</th>
                  <th className="num">Population</th>
                  <th>Current Priority</th>
                  <th>Edit Priority (1–5)</th>
                  <th>Min Essential Ratio</th>
                  <th className="num">Records</th>
                  <th className="num">Avg Demand</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {zones.map((z) => {
                  const ed = edits[z.id] || {
                    priority_level: z.priority_level,
                    min_essential_ratio: z.min_essential_ratio,
                  };
                  return (
                    <tr key={z.id}>
                      <td>
                        <strong>{z.zone_code}</strong>
                        {z.zone_name && <div style={{ fontSize: 11, color: '#70889e' }}>{z.zone_name}</div>}
                      </td>
                      <td>{z.zone_type}</td>
                      <td className="num">{z.population.toLocaleString()}</td>
                      <td><PriorityBadge level={z.priority_level} /></td>
                      <td>
                        <select
                          value={ed.priority_level}
                          onChange={(e) =>
                            setEdits({
                              ...edits,
                              [z.id]: { ...ed, priority_level: Number(e.target.value) },
                            })
                          }
                          style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid #d6e4f0' }}
                        >
                          {[5, 4, 3, 2, 1].map((p) => (
                            <option key={p} value={p}>{p}</option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <input
                          type="number"
                          min={0}
                          max={1}
                          step={0.05}
                          value={ed.min_essential_ratio}
                          onChange={(e) =>
                            setEdits({
                              ...edits,
                              [z.id]: { ...ed, min_essential_ratio: e.target.value },
                            })
                          }
                          style={{ width: 78, padding: '4px 8px', borderRadius: 6, border: '1px solid #d6e4f0' }}
                        />
                      </td>
                      <td className="num">{z.record_count.toLocaleString()}</td>
                      <td className="num">{z.avg_consumption !== null ? formatLiters(z.avg_consumption) : '—'}</td>
                      <td>
                        <div className="btn-row">
                          <button className="btn btn-secondary btn-sm" onClick={() => handleSavePriority(z.id)}>
                            <Save size={13} /> Save
                          </button>
                          <button className="btn btn-danger btn-sm" onClick={() => handleDelete(z)}>
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
                {zones.length === 0 && (
                  <tr><td colSpan={9} className="empty-state">No zones registered yet for this city.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
