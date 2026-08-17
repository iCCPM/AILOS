import { NavLink, Route, Routes } from "react-router-dom";
import { CompanionPage } from "./pages/CompanionPage";
import { ContentConsolePage } from "./pages/ContentConsolePage";
import { HelpPage } from "./pages/HelpPage";
import { KnowledgeMapPage } from "./pages/KnowledgeMapPage";
import { MistakesPage } from "./pages/MistakesPage";
import { SchoolPage } from "./pages/SchoolPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TodayPage } from "./pages/TodayPage";
import { TwinPage } from "./pages/TwinPage";

const nav = [
  { to: "/", label: "今日" },
  { to: "/map", label: "知识地图" },
  { to: "/mistakes", label: "错题本" },
  { to: "/school", label: "学校" },
  { to: "/twin", label: "画像" },
  { to: "/companion", label: "陪伴" },
  { to: "/crawl", label: "采集" },
  { to: "/settings", label: "设置" },
  { to: "/help", label: "说明" },
];

export function App() {
  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand-block">
          <p className="brand">Redmancy</p>
          <p className="tagline">温和陪伴，一步一步来</p>
        </div>
        <nav className="nav" aria-label="主导航">
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="main">
        <Routes>
          <Route path="/" element={<TodayPage />} />
          <Route path="/map" element={<KnowledgeMapPage />} />
          <Route path="/mistakes" element={<MistakesPage />} />
          <Route path="/school" element={<SchoolPage />} />
          <Route path="/twin" element={<TwinPage />} />
          <Route path="/companion" element={<CompanionPage />} />
          <Route path="/crawl" element={<ContentConsolePage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/help" element={<HelpPage />} />
        </Routes>
      </main>
    </div>
  );
}
