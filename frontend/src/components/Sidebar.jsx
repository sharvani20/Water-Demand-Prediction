import React from 'react';
import {
  LayoutDashboard,
  Building2,
  MapPin,
  UploadCloud,
  LineChart,
  BrainCircuit,
  CalendarClock,
  Scale,
  SlidersHorizontal,
  BarChart3,
  FileDown,
  Droplets,
} from 'lucide-react';

export const NAV_SECTIONS = [
  {
    label: 'Dashboard',
    items: [
      { id: 'overview', title: 'Overview', icon: LayoutDashboard },
    ],
  },
  {
    label: 'Data Management',
    items: [
      { id: 'cities', title: 'City Management', icon: Building2 },
      { id: 'zones', title: 'Zone Management', icon: MapPin },
      { id: 'upload', title: 'Dataset Upload', icon: UploadCloud },
      { id: 'history', title: 'Historical Analysis', icon: LineChart },
    ],
  },
  {
    label: 'AI Forecasting',
    items: [
      { id: 'training', title: 'Model Training', icon: BrainCircuit },
      { id: 'forecast', title: 'Demand Forecasting', icon: CalendarClock },
      { id: 'performance', title: 'Model Performance', icon: BarChart3 },
    ],
  },
  {
    label: 'Optimization',
    items: [
      { id: 'allocation', title: 'Optimal Water Allocation', icon: Scale },
      { id: 'simulation', title: 'Scenario Simulation', icon: SlidersHorizontal },
      { id: 'reports', title: 'Reports', icon: FileDown },
    ],
  },
];

export default function Sidebar({ activePage, onSelect, mobileOpen, onClose }) {
  return (
    <>
      <div className={`sidebar-overlay ${mobileOpen ? 'open' : ''}`} onClick={onClose} />
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <div className="sidebar-brand-icon">
            <Droplets size={20} />
          </div>
          <div>
            <h1>AquaOptima</h1>
            <span>AI Water Allocation System</span>
          </div>
        </div>
        <nav className="sidebar-nav">
          {NAV_SECTIONS.map((section) => (
            <div key={section.label}>
              <div className="sidebar-section-label">{section.label}</div>
              {section.items.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`nav-item ${activePage === item.id ? 'active' : ''}`}
                    onClick={() => {
                      onSelect(item.id);
                      onClose();
                    }}
                  >
                    <Icon size={16} />
                    <span>{item.title}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </nav>
        <div className="sidebar-footer">
          Final-Year BTech CSE Project<br />
          FastAPI • PostgreSQL • SciPy • XGBoost
        </div>
      </aside>
    </>
  );
}
