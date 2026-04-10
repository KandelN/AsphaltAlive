export default function TopBar({ tabs, activeTab, onChange }) {
  return (
    <header className="topbar">
      <div className="brand-left">
        <div className="mini-label">Team</div>
        <div className="team-name">Concrete Coder</div>
      </div>

      <div className="brand-center">
        <div className="app-name">AsphaltAlive</div>
        <div className="app-tagline">An interactive tool to analyze road status</div>
      </div>

      <nav className="tab-nav">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            className={tab.id === activeTab ? 'tab-button active' : 'tab-button'}
            onClick={() => onChange(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>
    </header>
  );
}
