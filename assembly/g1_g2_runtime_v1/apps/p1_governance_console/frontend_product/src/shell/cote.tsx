import { useContext, useMemo, useRef, useState } from "react";
import { ArrowLeft, Ellipsis, Maximize2, Minimize2, PanelBottomClose, PanelRightClose, Pin, X } from "lucide-react";
import { lignes, portee } from "../lib/contexte";
import { useMenu } from "../shared/menu";
import { SlotContext } from "./slots";
import { EspaceContext, Routeur, TabContext, useDefilement, useEspace, useMagasin } from "./tabs";
import { SpaceRoutes } from "./SpaceRoutes";
import type { Espace, Panneau, Zone } from "./espaces";

const rien = () => undefined;

/** Page affichée dans un panneau : son adresse, son historique et ses brouillons sont à elle. Ses liens ne touchent pas l'onglet central. */
export function PagePanneau({ p, visible }: { p: Panneau; visible: boolean }) {
  const { magasin: m, id } = useContext(EspaceContext)!; const box = useRef<HTMLElement>(null); const path = p.h[p.at]; const [infos, setInfos] = useState<HTMLElement | null>(null); const [n, setN] = useState(0);
  const slots = useMemo(() => ({ explorer: null, inspector: infos, use: (s: "explorer" | "inspector", d: number) => { if (s === "inspector") setN((x) => x + d); } }), [infos]); const tab = useMemo(() => ({ id: p.id, active: visible, durable: true }), [p.id, visible]); useDefilement(box, p.id, path, true, visible);
  return <div className="ob-cote-page" hidden={!visible} data-surface={p.id}><TabContext.Provider value={tab}><SlotContext.Provider value={slots}><Routeur path={path} aller={(to, remplacer) => m.naviguer(id, p.id, to, { remplacer })} reculer={(k) => void m.aller(id, k, p.id)}><section className="ob-page" ref={box}><SpaceRoutes path={path} environment="FOUNDER" guide={rien} panneau /></section><details className="ob-cote-infos" hidden={!n}><summary>Détails</summary><div ref={setInfos} /></details></Routeur></SlotContext.Provider></TabContext.Provider></div>;
}

/** Zone contextuelle, à droite ou sous le travail. Elle appartient à l'espace affiché. */
export function ZonePanneaux({ zone, children }: { zone: Zone; children: React.ReactNode }) {
  const m = useMagasin(); const e = useEspace(); const menu = useMenu(); const l = e.panneaux.filter((p) => p.zone === zone); const p = l.find((x) => x.id === e.vu[zone]) || l[l.length - 1]; const o = m.panneaux;
  if (!p) return <>{children}</>; const reduit = e.reduit[zone]; const grand = e.grand === p.id;
  const plus = (x: React.MouseEvent) => menu(x, [{ label: "Ouvrir dans un nouvel onglet", run: () => o.enOnglet(e.id, p.id) }, { label: p.epingle ? "Ne plus épingler" : "Épingler", hint: p.epingle ? undefined : "reste quand un autre s’ouvre", run: () => o.epingler(e.id, p.id) }, { label: zone === "droite" ? "Placer sous le travail" : "Placer à droite", run: () => o.deplacer(e.id, p.id, zone === "droite" ? "bas" : "droite") }, "-", { label: "Disposition précédente", hint: "Alt Maj D", disabled: !e.avant.length, run: () => o.precedente(e.id) }]);
  const contexte = (x: React.MouseEvent) => menu(x, [{ title: "Contexte de ce panneau" }, ...lignes(p.ctx).map(([k, v]) => ({ label: k, hint: v, run: () => void navigator.clipboard.writeText(v) })), "-", { title: p.ctx.lie ? "Références seulement, rien n’est envoyé" : "Ni dossier ni chantier reçus" }]);
  return <>
    {reduit && <nav className={`ob-cote-rail ${zone}`} aria-label="Panneaux réduits">{l.map((x) => <button key={x.id} type="button" title={`Rouvrir : ${x.titre}`} onClick={() => o.voir(e.id, x.id)}>{x.titre}</button>)}</nav>}
    <div className="ob-cote-in" hidden={reduit}><header className="ob-cote-tete">
      {p.at > 0 && <button type="button" title="Page précédente de ce panneau" onClick={() => m.aller(e.id, -1, p.id)}><ArrowLeft size={14} /></button>}
      {l.length > 1 ? <div role="tablist" aria-label="Panneaux ouverts">{l.map((x) => <button key={x.id} type="button" role="tab" aria-selected={x === p} className={x === p ? "on" : ""} title={`${x.titre}, ${portee(x.ctx)}`} onClick={() => o.voir(e.id, x.id)}>{x.epingle && <Pin size={11} aria-label="Épinglé" />}{x.titre}</button>)}</div> : <strong title={p.titre}>{p.epingle && <Pin size={11} aria-label="Épinglé" />}{p.titre}</strong>}
      <button type="button" className="ob-cote-ctx" title={p.ctx.lie ? "Contexte pris à l’ouverture. Cliquez pour le lire" : "Cet outil n’a reçu ni chantier ni dossier"} onClick={contexte}>{portee(p.ctx)}</button>
      <span><button type="button" title="Autres gestes" aria-label="Autres gestes sur ce panneau" onClick={plus}><Ellipsis size={15} /></button><button type="button" title={grand ? "Reprendre sa taille" : "Agrandir temporairement"} onClick={() => o.agrandir(e.id, p.id)}>{grand ? <Minimize2 size={14} /> : <Maximize2 size={14} />}</button><button type="button" title="Réduire" onClick={() => o.reduire(e.id, zone)}>{zone === "droite" ? <PanelRightClose size={15} /> : <PanelBottomClose size={15} />}</button><button type="button" title="Fermer : votre travail reprend sa place" aria-label={`Fermer ${p.titre}`} onClick={() => o.fermer(e.id, p.id)}><X size={15} /></button></span>
    </header><div className="ob-cote-corps">{children}</div></div></>;
}
export const panneauVu = (e: Espace, zone: Zone) => { const l = e.panneaux.filter((p) => p.zone === zone); return l.find((x) => x.id === e.vu[zone]) || l[l.length - 1]; };
