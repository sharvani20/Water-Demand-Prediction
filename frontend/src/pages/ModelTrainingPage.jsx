import React, { useEffect, useState } from 'react';
import { BrainCircuit, CheckCircle2 } from 'lucide-react';
import { api, formatLiters } from '../api';
import SyntheticDataNotice from '../components/SyntheticDataNotice';

export default function ModelTrainingPage({ activeCity }) {
  const [trainRatio, setTrainRatio] = useState(0.7);
  const [valRatio, setValRatio] = useState(0.15);
  const [training, setTraining] = useState(false);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState('');

  const loadHistory = async () => {
    if (!activeCity) return;
    try {
      const evals = await api.get(`/api/models/evaluations?city_id=${activeCity.id}`);
      setHistory(evals);
    } catch {
      setHistory([]);
    }
  };

  useEffect(() => {
    setResult(null);
    setError('');
    loadHistory();
  }, [activeCity]);

  if (!activeCity) {
    return <div className="card empty-state">Select a city to train demand prediction models.</div>;
  }

  const testRatio = Math.max(0.05, Number((1 - trainRatio - valRatio).toFixed(2)));

  const handleTrain = async () => {
    if (trainRatio + valRatio >= 0.96) {
      setError('Train + Validation ratios must leave room for the chronological test split.');
      return;
    }
    setTraining(true);
    setError('');
    try {
      const res = await api.post('/api/models/train', {
        city_id: activeCity.id,
        train_ratio: Number(trainRatio),
        val_ratio: Number(valRatio),
      });
      setResult(res);
      await loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setTraining(false);
    }
  };

  return (
    <div>
      <SyntheticDataNotice city={activeCity} />

      <div className="banner banner-info">
        <div>
          <strong>Anti-Leakage Methodology:</strong> Historical data is split{' '}
          <strong>chronologically</strong> by date (Train → Validation → Test). Lag features (
          <code>prev_day_consumption</code>, <code>prev_7day_avg_consumption</code>) are shifted by
          1 day per zone. Models trained: <strong>Baseline (7-Day Avg)</strong>,{' '}
          <strong>Random Forest</strong>, and <strong>XGBoost</strong>. Best model is automatically
          selected by <strong>Validation RMSE</strong> and saved to disk.
        </div>
      </div>

      {error && <div className="banner banner-danger">{error}</div>}
      {result && (
        <div className="banner banner-success">
          <CheckCircle2 size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Training Complete ({result.training_run_id}):</strong> Selected best model:{' '}
            <strong>{result.selected_model}</strong> based on validation RMSE. Saved artifact for{' '}
            {result.city_name}.
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Train Models for {activeCity.name}</h3>
            <p className="card-subtitle">
              Chronological split: {Math.round(trainRatio * 100)}% Train / {Math.round(valRatio * 100)}% Validation / {Math.round(testRatio * 100)}% Test
            </p>
          </div>
        </div>
        <div className="form-grid">
          <div className="form-field">
            <label>Train Ratio (Chronological Start)</label>
            <input
              type="number"
              min={0.5}
              max={0.85}
              step={0.05}
              value={trainRatio}
              onChange={(e) => setTrainRatio(Number(e.target.value))}
            />
          </div>
          <div className="form-field">
            <label>Validation Ratio (Middle Window)</label>
            <input
              type="number"
              min={0.05}
              max={0.3}
              step={0.05}
              value={valRatio}
              onChange={(e) => setValRatio(Number(e.target.value))}
            />
          </div>
          <div className="form-field">
            <label>Held-Out Test Ratio</label>
            <input type="text" disabled value={`${Math.round(testRatio * 100)}% (latest dates)`} />
          </div>
          <div>
            <button className="btn btn-primary" onClick={handleTrain} disabled={training}>
              <BrainCircuit size={15} />
              {training ? 'Training Models...' : 'Train & Select Best Model'}
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Evaluation History ({history.length})</h3>
            <p className="card-subtitle">All chronological training runs saved in PostgreSQL</p>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Run ID</th>
                <th>Model</th>
                <th>Status</th>
                <th className="num">Val MAE</th>
                <th className="num">Val RMSE</th>
                <th className="num">Val R²</th>
                <th className="num">Test MAE</th>
                <th className="num">Test RMSE</th>
                <th className="num">Test R²</th>
                <th>Test Date Window</th>
              </tr>
            </thead>
            <tbody>
              {history.map((e) => (
                <tr key={e.id}>
                  <td><code>{e.training_run_id}</code></td>
                  <td><strong>{e.model_name}</strong></td>
                  <td>
                    {e.is_selected ? (
                      <span className="badge badge-selected">Selected</span>
                    ) : (
                      <span className="badge badge-p2">Evaluated</span>
                    )}
                  </td>
                  <td className="num">{formatLiters(e.val_mae)}</td>
                  <td className="num">{formatLiters(e.val_rmse)}</td>
                  <td className="num">{e.val_r2.toFixed(4)}</td>
                  <td className="num">{formatLiters(e.test_mae)}</td>
                  <td className="num">{formatLiters(e.test_rmse)}</td>
                  <td className="num">{e.test_r2.toFixed(4)}</td>
                  <td style={{ fontSize: 12 }}>{e.test_date_range}</td>
                </tr>
              ))}
              {history.length === 0 && (
                <tr><td colSpan={10} className="empty-state">No training runs yet. Click &quot;Train &amp; Select Best Model&quot; above.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
