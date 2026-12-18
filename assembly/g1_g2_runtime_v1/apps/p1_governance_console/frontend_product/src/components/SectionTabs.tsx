import { NavLink } from "react-router-dom";
import { useMenuMode } from "../App";

const GROUPS = {
  organisation: { title: "Mon organisation", tabs: [{ to: "/organization", label: "Personnes et services" }, { to: "/agents", label: "Assistants" }] },
  ia: { title: "Travailler avec une IA", tabs: [{ to: "/projects", label: "Missions" }, { to: "/approvals", label: "Approbations" }] },
} as const;

// Onglets visibles seulement avec le nouveau menu : ils réunissent des pages voisines sous une même entrée.
export function SectionTabs({ group }: { group: keyof typeof GROUPS }) {
  const mode = useMenuMode();
  if (mode !== "new") return null;
  const tabs = GROUPS[group].tabs;
  return <nav className="section-tabs" aria-label={GROUPS[group].title}>{tabs.map((t) => <NavLink key={t.to} to={t.to} className={({ isActive }) => `section-tab ${isActive ? "active" : ""}`}>{t.label}</NavLink>)}</nav>;
}
