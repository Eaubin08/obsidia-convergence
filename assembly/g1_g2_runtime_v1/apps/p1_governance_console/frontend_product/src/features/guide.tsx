import { useState, useSyncExternalStore } from "react";
import { Link } from "react-router-dom";
import { useEnvironment } from "../App";
import { Btn } from "../shared/ui";
import { Legend } from "../shared/etat";
import { FIRST, FIRST_CLIENT, type Guide, GUIDES_CLIENT, GUIDES_FONDATEUR } from "../lib/parcours";

type Memo = { step: number; first: "ouvert" | "masque" | "fini"; seen: string[]; hints: boolean };
const NEW: Memo = { step: 0, first: "ouvert", seen: [], hints: true };
const memo: Record<string, Memo> = {}; const ears = new Set<() => void>(); const key = (e: string) => `obsidia.guide.${e}`;
const read = (e: string) => (memo[e] ||= (() => { try { return { ...NEW, ...JSON.parse(localStorage.getItem(key(e)) || "{}") }; } catch { return NEW; } })());
const listen = (f: () => void) => { ears.add(f); return () => { ears.delete(f); }; };
export function useGuides() { const { environment } = useEnvironment(); const founder = environment === "FOUNDER"; const m = useSyncExternalStore(listen, () => read(environment)); return { m, set: (x: Partial<Memo>) => { memo[environment] = { ...read(environment), ...x }; try { localStorage.setItem(key(environment), JSON.stringify(memo[environment])); } catch { /* stockage plein */ } ears.forEach((f) => f()); }, first: founder ? FIRST : FIRST_CLIENT, all: founder ? GUIDES_FONDATEUR : GUIDES_CLIENT }; }
const at = (all: Guide[], path: string) => all.find((g) => g.at.test(path.split("?")[0]));

/** Guide général : une étape à la fois, facultatif, repris où on l'a laissé. */
export function FirstGuide({ onGo }: { onGo?: () => void }) {
  const { m, set, first } = useGuides(); const i = Math.min(m.step, first.length - 1); const s = first[i]; const end = i === first.length - 1;
  return <section className="ob-first" aria-label="Guide de première utilisation"><header><h2>{s.title}</h2><small>Étape {i + 1} sur {first.length}</small></header><p>{s.text}</p><div className="ob-actions">{s.to && <Link className="ob-btn" to={s.to} onClick={onGo}>{s.go}</Link>}<Btn kind="primary" onClick={() => (end ? set({ first: "fini", step: 0 }) : set({ step: i + 1, first: "ouvert" }))}>{end ? "Terminer" : "Étape suivante"}</Btn>{i > 0 && <Btn kind="quiet" onClick={() => set({ step: i - 1 })}>Précédente</Btn>}{m.first === "ouvert" && <Btn kind="quiet" title="Il reste accessible par le bouton Guide" onClick={() => set({ first: "masque" })}>Masquer</Btn>}</div></section>;
}
/** Quatre réponses, toujours dans le même ordre. */
function Sheet({ g, onGo }: { g: Guide; onGo: () => void }) { return <article className="ob-guide"><h3>À quoi cela sert</h3><p>{g.what}</p><h3>Quand l’utiliser</h3><p>{g.when}</p><h3>Comment commencer</h3><ol className="ob-pas">{g.start.map((s, i) => <li key={i}>{s.text}{s.to && <> <Link to={s.to} onClick={onGo}>{s.go}</Link></>}</li>)}</ol><h3>Ce qui se passe ensuite</h3><p>{g.then}</p></article>; }
export function GuidePanel({ path, onClose, ask }: { path: string; onClose: () => void; ask?: () => void }) {
  const { m, set, all } = useGuides(); const here = at(all, path); const [pick, setPick] = useState<string>(here?.id || ""); const g = all.find((x) => x.id === pick); const [first, setFirst] = useState(!here && m.first !== "fini");
  return <aside className="ob-drawer" aria-label="Guide"><header><h2>{first ? "Découvrir Obsidia" : g?.title || "Guides"}</h2><Btn kind="quiet" onClick={onClose}>Fermer</Btn></header>
    {first ? <FirstGuide /> : g && <Sheet g={g} onGo={() => undefined} />}
    <section className="ob-block">{ask && <p><button type="button" className="ob-link" onClick={ask}>Parcours détaillés et questions libres</button></p>}<h3>Autres guides</h3><ul className="ob-list tight">{!first && <li><button type="button" onClick={() => { set({ first: m.first === "fini" ? "ouvert" : m.first }); setFirst(true); }}>Première utilisation</button></li>}{all.filter((x) => first || x.id !== pick).map((x) => <li key={x.id}><button type="button" onClick={() => { setPick(x.id); setFirst(false); }}>{x.title}</button></li>)}</ul></section>
    <details><summary>Que veulent dire les couleurs ?</summary><Legend /></details><label className="ob-check"><input type="checkbox" checked={m.hints} onChange={(e) => set({ hints: e.target.checked })} /> Proposer le guide à ma première visite d’un espace</label></aside>;
}
/** Une ligne, une seule fois par espace. */
export function GuideHint({ path, open }: { path: string; open: () => void }) {
  const { m, set, all } = useGuides(); const g = at(all, path); if (!g || !m.hints || m.seen.includes(g.id)) return null; const seen = () => set({ seen: [...m.seen, g.id] });
  return <p className="ob-hint"><span><strong>{g.title}.</strong> {g.what}</span><Btn onClick={() => { seen(); open(); }}>Lire le guide</Btn><Btn kind="quiet" onClick={seen}>Compris</Btn></p>;
}
