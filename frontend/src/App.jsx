import React, { useCallback, useEffect, useState } from 'react';
import { Menu } from 'lucide-react';
import { api } from './api';
import Sidebar, { NAV_SECTIONS } from './components/Sidebar';
import OverviewPage from './pages/OverviewPage';
import CityManagementPage from './pages/CityManagementPage';
import ZoneManagementPage from './pages/ZoneManagementPage';
import DatasetUploadPage from './pages/DatasetUploadPage';
import HistoricalAnalysisPage from './pages/HistoricalAnalysisPage';
import ModelTrainingPage from './pages/ModelTrainingPage';
import DemandForecastingPage from './pages/DemandForecastingPage';
import AllocationPage from './pages/AllocationPage';
import ScenarioSimulationPage from './pages/ScenarioSimulationPage';
import ModelPerformancePage from './pages/ModelPerformancePage';
import ReportsPage from './pages/ReportsPage';

const PAGE_TITLES = NAV_SECTIONS.flatMap((s) => s.items).reduce((acc, item) => {
  acc[item.id] = item.title;
  return acc;
}, {});

export default function App() {
  const [activePage, setActivePage] = useState('overview');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [cities, setCities] = useState([]);
  const [activeCityId, setActiveCityId] = useState(null);
  const [apiError, setApiError] = useState('');

  const refreshCities = useCallback(async (preferCityId = null) => {
    try {
      const list = await api.get('/api/cities');
      setCities(list);
      setApiError('');
      setActiveCityId((prev) => {
        if (preferCityId && list.some((c) => c.id === preferCityId)) return preferCityId;
        if (prev && list.some((c) => c.id === prev)) return prev;
        return list.length > 0 ? list[0].id : null;
      });
    } catch (err) {
      setApiError(
        `Cannot connect to backend API (${err.message}). Make sure FastAPI is running on http://127.0.0.1:8000.`
      );
    }
  }, []);

  useEffect(() => {
    refreshCities();
  }, [refreshCities]);

  const activeCity = cities.find((c) => c.id === activeCityId) || null;

  const renderPage = () => {
    switch (activePage) {
      case 'overview':
        return <OverviewPage activeCity={activeCity} onNavigate={setActivePage} />;
      case 'cities':
        return (
          <CityManagementPage
            cities={cities}
            activeCity={activeCity}
            onSelectCity={setActiveCityId}
            onRefreshCities={refreshCities}
          />
        );
      case 'zones':
        return <ZoneManagementPage activeCity={activeCity} onRefreshCities={refreshCities} />;
      case 'upload':
        return <DatasetUploadPage onRefreshCities={refreshCities} />;
      case 'history':
        return <HistoricalAnalysisPage activeCity={activeCity} />;
      case 'training':
        return <ModelTrainingPage activeCity={activeCity} />;
      case 'forecast':
        return <DemandForecastingPage activeCity={activeCity} />;
      case 'allocation':
        return <AllocationPage activeCity={activeCity} />;
      case 'simulation':
        return <ScenarioSimulationPage activeCity={activeCity} />;
      case 'performance':
        return <ModelPerformancePage activeCity={activeCity} />;
      case 'reports':
        return <ReportsPage activeCity={activeCity} />;
      default:
        return <OverviewPage activeCity={activeCity} onNavigate={setActivePage} />;
    }
  };

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onSelect={setActivePage}
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
      />

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="menu-toggle"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle navigation"
            >
              <Menu size={18} />
            </button>
            <h2 className="topbar-title">{PAGE_TITLES[activePage] || 'Dashboard'}</h2>
          </div>

          <div className="topbar-right">
            {activeCity?.is_synthetic && (
              <span className="badge badge-synthetic">Synthetic Demo Data</span>
            )}
            <div className="city-selector-group">
              <label htmlFor="city-select">City:</label>
              <select
                id="city-select"
                value={activeCityId ?? ''}
                onChange={(e) => setActiveCityId(e.target.value ? Number(e.target.value) : null)}
              >
                {cities.length === 0 ? (
                  <option value="">No cities yet</option>
                ) : (
                  cities.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>
        </header>

        <main className="content">
          {apiError && <div className="banner banner-danger">{apiError}</div>}
          {renderPage()}
        </main>
      </div>
    </div>
  );
}
