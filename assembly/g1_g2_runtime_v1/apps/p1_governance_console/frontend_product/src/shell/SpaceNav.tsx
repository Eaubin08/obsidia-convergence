import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpRight, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useStored } from "../shared/api";
import { itemOf, type Space } from "../workspaces/founder/tree";
import { clientTree } from "../workspaces/p1_client/tree";
import { locate } from "../workspaces/tree";

/** Navigation interne d'un espace (organe d’Obsidia ou P1). Repliable ; elle reste en place pendant toute la visite. */
export function SpaceFrame({ space, path, children }: { space: Space; path: string; children: React.ReactNode }) {
  const [open, setOpen] = useStored(`obsidia.space.${space.id}`, true); const on = itemOf(path);
  return <div className={`ob-spaceframe ${open ? "" : "closed"}`}><nav className="ob-spacenav" aria-label={space.title}>
    <header>{open && <Link to={space.home}>{space.title}</Link>}<button type="button" title={open ? "Replier la navigation de l’espace" : "Déplier la navigation de l’espace"} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <PanelLeftClose size={15} /> : <PanelLeftOpen size={15} />}</button></header>
    {open && space.groups.map((g) => <section key={g.label || "_"}>{g.label && <h3>{g.label}</h3>}{g.items.map((i) => <Link key={i.id} to={i.to!} className={on === i.to ? "on" : ""} aria-current={on === i.to ? "page" : undefined}>{i.label}</Link>)}{g.also?.map((i) => <Link key={i.id} to={i.to!} className="also" title="Ouvre l’espace principal de cette fonctionnalité">{i.label}<ArrowUpRight size={12} aria-hidden /></Link>)}</section>)}
  </nav><div className="ob-spacebody">{children}</div></div>;
}

/** Côté Client, les vues d'une même entrée s'affichent en tête de page. */
export function ClientViews({ path }: { path: string }) {
  const { pathname } = useLocation(); const go = useNavigate(); const at = locate(clientTree, path); const top = at?.node.children ? at.node : at?.trail[0]; if (!top?.children || !pathname) return null;
  const here = top.children.find((c) => c.to === path) || top.children.find((c) => c.to === path.split("?")[0]);
  const long = top.children.length > 6; const first = long ? top.children.slice(0, 3) : top.children; const rest = long ? top.children.slice(3) : [];
  return <nav className="ob-subtabs ob-views" aria-label={top.label}>{first.map((c) => <Link key={c.id} to={c.to!} className={here?.id === c.id ? "on" : ""}>{c.label}</Link>)}{long && <select aria-label={`Autres vues : ${top.label}`} className={rest.includes(here!) ? "on" : ""} value={rest.includes(here!) ? here!.to : ""} onChange={(e) => e.target.value && go(e.target.value)}><option value="">Détails…</option>{rest.map((c) => <option key={c.id} value={c.to}>{c.label}</option>)}</select>}</nav>;
}
