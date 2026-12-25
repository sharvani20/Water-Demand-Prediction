import React, { useState } from 'react';
import { UploadCloud, FileCheck2, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { api } from '../api';

export default function DatasetUploadPage({ onRefreshCities }) {
  const [datasetType, setDatasetType] = useState('consumption');
  const [file, setFile] = useState(null);
  const [isSynthetic, setIsSynthetic] = useState(true);
  const [autoCreateZones, setAutoCreateZones] = useState(true);
  const [validation, setValidation] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handlePreview = async () => {
    if (!file) return;
    setLoading(true);
    setError('');
    setUploadResult(null);
    try {
      const fd = new FormData();
      fd.append('dataset_type', datasetType);
      fd.append('file', file);
      const res = await api.upload('/api/datasets/preview', fd);
      setValidation(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError('');
    setUploadResult(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('is_synthetic', String(isSynthetic));
      if (datasetType === 'consumption') {
        fd.append('auto_create_missing_zones', String(autoCreateZones));
      }
      const endpoint =
        datasetType === 'consumption'
          ? '/api/datasets/upload-consumption'
          : '/api/datasets/upload-zones';
      const res = await api.upload(endpoint, fd);
      setValidation(res);
      setUploadResult(res);
      await onRefreshCities();
    } catch (err) {
      setError(err.message);
      if (err.payload?.detail?.validation) {
        setValidation(err.payload.detail.validation);
      }
    } finally {
      setLoading(false);
    }
  };

  const reportData = uploadResult || validation;

  return (
    <div>
      <div className="banner banner-info">
        <div>
          <strong>Required CSV Columns</strong><br />
          • <strong>Historical Consumption:</strong> <code>city, zone_id, date, consumption_liters, temperature_c, rainfall_mm</code><br />
          • <strong>Zone Metadata:</strong> <code>city, zone_id, zone_type, population, priority_level</code><br />
          Upload Zones metadata first when adding a new city so populations and priorities are stored accurately.
        </div>
      </div>

      {error && <div className="banner banner-danger">{error}</div>}
      {uploadResult && (
        <div className="banner banner-success">
          <CheckCircle2 size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Stored in PostgreSQL:</strong> {uploadResult.inserted_rows.toLocaleString()} inserted,{' '}
            {uploadResult.updated_rows.toLocaleString()} updated,{' '}
            {uploadResult.skipped_rows.toLocaleString()} skipped.
            {uploadResult.auto_registered_cities?.length > 0 && (
              <> Auto-registered cities: <strong>{uploadResult.auto_registered_cities.join(', ')}</strong>.</>
            )}
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Upload &amp; Validate CSV Dataset</h3>
            <p className="card-subtitle">Preview validates columns, missing values, duplicates, dates, and numeric ranges before storing</p>
          </div>
        </div>

        <div className="form-grid">
          <div className="form-field">
            <label>Dataset Type</label>
            <select
              value={datasetType}
              onChange={(e) => {
                setDatasetType(e.target.value);
                setValidation(null);
                setUploadResult(null);
              }}
            >
              <option value="consumption">Historical Water Consumption CSV</option>
              <option value="zones">Zone Metadata CSV</option>
            </select>
          </div>

          <div className="form-field">
            <label>CSV File</label>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                setValidation(null);
                setUploadResult(null);
                setError('');
              }}
            />
          </div>

          <div className="form-field">
            <label>Dataset Classification</label>
            <select
              value={isSynthetic ? 'true' : 'false'}
              onChange={(e) => setIsSynthetic(e.target.value === 'true')}
            >
              <option value="true">Synthetic / Demo Dataset</option>
              <option value="false">Real Municipal Dataset</option>
            </select>
          </div>
        </div>

        {datasetType === 'consumption' && (
          <div style={{ marginTop: 12 }}>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
              <input
                type="checkbox"
                checked={autoCreateZones}
                onChange={(e) => setAutoCreateZones(e.target.checked)}
              />
              Auto-register missing zones if not uploaded yet (defaults to Residential, priority 3)
            </label>
          </div>
        )}

        <div className="btn-row" style={{ marginTop: 16 }}>
          <button className="btn btn-secondary" onClick={handlePreview} disabled={!file || loading}>
            <FileCheck2 size={15} />
            {loading ? 'Validating...' : 'Preview & Validate'}
          </button>
          <button className="btn btn-primary" onClick={handleUpload} disabled={!file || loading}>
            <UploadCloud size={15} />
            {loading ? 'Uploading...' : 'Validate & Store in PostgreSQL'}
          </button>
        </div>
      </div>

      {reportData && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Validation Summary</h3>
                <p className="card-subtitle">
                  {reportData.valid ? 'Dataset passed all validation checks' : 'Validation issues detected — review below'}
                </p>
              </div>
              <span className={`badge ${reportData.valid ? 'badge-selected' : 'badge-p5'}`}>
                {reportData.valid ? 'VALID' : 'ISSUES FOUND'}
              </span>
            </div>

            <div className="grid-cards" style={{ marginBottom: 12 }}>
              <div className="summary-card">
                <div>
                  <div className="summary-label">Total Rows</div>
                  <div className="summary-value">{reportData.total_rows.toLocaleString()}</div>
                </div>
              </div>
              <div className="summary-card accent-green">
                <div>
                  <div className="summary-label">Valid Rows</div>
                  <div className="summary-value">{reportData.valid_rows.toLocaleString()}</div>
                </div>
              </div>
              <div className={`summary-card ${reportData.error_count > 0 ? 'accent-red' : 'accent-green'}`}>
                <div>
                  <div className="summary-label">Errors</div>
                  <div className="summary-value">{reportData.error_count}</div>
                </div>
              </div>
              <div className={`summary-card ${reportData.duplicate_count > 0 ? 'accent-amber' : 'accent-teal'}`}>
                <div>
                  <div className="summary-label">Duplicates</div>
                  <div className="summary-value">{reportData.duplicate_count}</div>
                </div>
              </div>
            </div>

            <p style={{ fontSize: 13, color: '#4a647c', margin: '4px 0' }}>
              <strong>Detected Cities:</strong> {reportData.cities_detected.join(', ') || 'None'} &nbsp;|&nbsp;
              <strong>Date Range:</strong> {reportData.date_range || 'N/A'} &nbsp;|&nbsp;
              <strong>Missing Values:</strong>{' '}
              {Object.entries(reportData.missing_values)
                .map(([k, v]) => `${k}: ${v}`)
                .join(', ')}
            </p>

            {reportData.issues?.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <div className="banner banner-warning" style={{ marginBottom: 8 }}>
                  <AlertTriangle size={16} />
                  <div>Showing up to {reportData.issues.length} validation issue(s) (errors &amp; duplicates).</div>
                </div>
                <div className="table-wrap" style={{ maxHeight: 240, overflowY: 'auto' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Row</th>
                        <th>Column</th>
                        <th>Severity</th>
                        <th>Message</th>
                      </tr>
                    </thead>
                    <tbody>
                      {reportData.issues.map((issue, idx) => (
                        <tr key={idx}>
                          <td>{issue.row ?? '—'}</td>
                          <td><code>{issue.column || 'schema'}</code></td>
                          <td>
                            <span className={`badge ${issue.severity === 'error' ? 'badge-p5' : 'badge-p4'}`}>
                              {issue.severity}
                            </span>
                          </td>
                          <td>{issue.message}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          {reportData.preview?.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Data Preview (First {reportData.preview.length} Rows)</h3>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      {reportData.found_columns.map((col) => (
                        <th key={col}>{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {reportData.preview.map((row, idx) => (
                      <tr key={idx}>
                        {reportData.found_columns.map((col) => (
                          <td key={col}>{row[col] === '' ? <span style={{ color: '#b91c1c' }}>(empty)</span> : row[col]}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
