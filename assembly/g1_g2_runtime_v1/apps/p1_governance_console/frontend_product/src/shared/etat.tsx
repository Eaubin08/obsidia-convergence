import { CheckCheck, Circle, CircleHelp, Eye, Hourglass, OctagonX, Play, RotateCcw } from "lucide-react";

/** Huit états, les mêmes partout. Une couleur ne dit ni la famille, ni l'autorisation, ni la maturité : seulement où en est le travail. Le mot et l'icône l'accompagnent toujours. */
export type Code = "ACTIVITE" | "ATTENTE" | "BLOQUE" | "REPRENDRE" | "EXAMINER" | "INACTIF" | "TERMINE" | "NON_VERIFIE";
export const ETATS: Record<Code, { label: string; what: string; icon: typeof Play }> = {
  ACTIVITE: { label: "En activité", what: "Un travail est réellement en cours.", icon: Play }, ATTENTE: { label: "En attente", what: "Une réponse précise est attendue.", icon: Hourglass }, BLOQUE: { label: "Bloqué", what: "Un obstacle empêche de continuer.", icon: OctagonX }, REPRENDRE: { label: "À reprendre", what: "Travail interrompu, et la reprise est possible.", icon: RotateCcw },
  EXAMINER: { label: "À examiner", what: "Un résultat ou une situation est à lire.", icon: Eye }, INACTIF: { label: "Inactif", what: "Rien ne s’y passe en ce moment.", icon: Circle }, TERMINE: { label: "Terminé", what: "L’achèvement est constaté.", icon: CheckCheck }, NON_VERIFIE: { label: "Non vérifié", what: "Informations insuffisantes ou trop anciennes.", icon: CircleHelp },
};
/** Mots de l'hôte vers les huit états. Un mot inconnu devient « non vérifié », jamais « actif ». */
const FROM: Record<string, Code> = { ATTEND: "ATTENTE", TRAVAILLE: "ACTIVITE", OUVERT: "INACTIF", INCONNU: "NON_VERIFIE", WORKING: "ACTIVITE", LIVE: "ACTIVITE", WAITING: "ATTENTE", IDLE: "INACTIF", QUIET: "INACTIF", PAUSED: "REPRENDRE", ENDED: "TERMINE" };
export const codeOf = (x?: string): Code => (x && x in ETATS ? (x as Code) : FROM[x || ""] || "NON_VERIFIE");
/** `propre` : le mot affiché n'est pas celui du code commun, son explication non plus. */
export function EtatMark({ code, title, label, propre }: { code?: string; title?: string; label?: string; propre?: boolean }) { const c = codeOf(code); const e = ETATS[c]; const I = e.icon; return <span className={`ob-st ${c}`} title={[propre ? "" : e.what, title].filter(Boolean).join(" ")}><I size={13} strokeWidth={2.4} aria-hidden />{label || e.label}</span>; }
export function EtatIcon({ code }: { code?: string }) { const c = codeOf(code); const I = ETATS[c].icon; return <I size={13} strokeWidth={2.4} className={`ob-st-i ${c}`} aria-label={ETATS[c].label} />; }
export const Legend = () => <ul className="ob-legend">{(Object.keys(ETATS) as Code[]).map((c) => <li key={c}><EtatMark code={c} /><span>{ETATS[c].what}</span></li>)}</ul>;
