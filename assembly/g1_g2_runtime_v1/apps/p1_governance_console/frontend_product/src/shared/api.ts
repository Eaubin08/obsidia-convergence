import { api, get, post } from "../lib/api";
import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { TabContext } from "../shell/tabs";

export { api, get, post };
export type Any = Record<string, any>;

const REASONS: Record<string, string> = {
  ACTIONS_REQUIRED: "Rien à enregistrer.", CHANTIER_UNKNOWN: "Ce chantier n’existe plus.", PARENT_CYCLE: "Un chantier ne peut pas être rangé dans lui-même.", NAME_REQUIRED: "Donnez un nom.", HAS_SUBPROJECTS: "Ce chantier contient des sous-chantiers : déplacez-les d’abord.", P1_PROJECT_NOT_REMOVABLE_HERE: "Un projet du registre P1 ne se supprime pas ici.", NOTHING_TO_UNDO: "Rien à annuler.", ONLY_LAST_CAN_BE_UNDONE: "Seule la dernière action s’annule.", PATH_TOO_WIDE: "Ce dossier est trop large pour un chantier (disque ou dossier personnel entier).", REFERENCE_UNKNOWN: "Élément introuvable.",
  FOUNDER_SPACE_ONLY: "Réservé à l’espace Fondateur.", FOUNDER_KEY_REFUSED: "Cette clé n’est pas la bonne.", ORIGIN_REFUSED: "Demande refusée : elle ne vient pas de cette page.",
  PATH_NOT_FOUND: "Cet emplacement n’existe pas ou plus.", PATH_PROTECTED: "Emplacement protégé (clés, jetons, identifiants) : il n’est pas lu ici.", ACCESS_REFUSED_BY_WINDOWS: "Windows refuse l’accès à ce dossier.", PATH_INVALID: "Chemin non valide.",
  PREVIEW_NOT_AVAILABLE_FOR_BINARY: "Fichier binaire : pas d’aperçu texte.", PREVIEW_NOT_AVAILABLE: "Pas d’aperçu pour ce format.", EXECUTABLE_NOT_OPENED_FROM_HERE: "Les programmes et scripts ne sont pas lancés depuis l’explorateur.",
  EXECUTABLE_NOT_FOUND: "L’outil n’est pas installé ou introuvable sur cette machine.", WORKING_DIRECTORY_NOT_FOUND: "Le dossier de travail n’existe pas.", SESSION_ALREADY_OPEN_HERE: "Cette conversation est déjà ouverte ici.", SESSION_NOT_RUNNING: "Cette session est terminée.",
  TERMINAL_COMPONENT_NOT_INSTALLED: "Le composant de terminal n’est pas installé.", OLLAMA_MODEL_REQUIRED: "Choisissez un modèle.", OLLAMA_MODEL_NOT_AVAILABLE: "Ce modèle n’est pas disponible dans Ollama.", SESSION_NOT_FOUND: "Session introuvable.", PROJECT_NOT_FOUND: "Projet introuvable.",
  NAME_ALREADY_USED: "Ce nom est déjà pris à cet endroit.", NAME_INVALID: "Windows n’accepte pas ce nom.", NOT_A_FILE: "Ce n’est pas un fichier.", NO_APPLICATION_FOR_THIS_TYPE: "Windows n’a pas d’application pour ce type de fichier.", IMAGE_NOT_READABLE: "Cette image n’est pas lisible.", RESTORE_FAILED: "Windows a refusé la restauration.", NOT_A_FOLDER: "Ce n’est pas un dossier.", FILE_IN_USE: "Un autre programme utilise ce fichier.", DISK_FULL: "Le disque est plein.", CANCELLED: "Opération annulée.", SYSTEM_FOLDER_NOT_MODIFIED_FROM_HERE: "Cet emplacement du système ne se déplace pas.", FOLDER_INTO_ITSELF: "Un dossier ne se copie pas dans lui-même.", LINKS_ARE_NOT_COPIED: "Ce dossier contient un lien ou une jonction : il n’est pas copié.", CONTAINS_PROTECTED_FILES: "Ce dossier contient des fichiers protégés (clés, jetons) : il n’est pas copié.", TRASH_NOT_AVAILABLE_HERE: "Pas de corbeille sur ce volume : suppression refusée plutôt que définitive.", TRASH_FAILED: "Windows a refusé la mise à la corbeille", FILE_OPERATION_FAILED: "Windows a refusé l’opération", P1_SERVICE_NOT_REACHABLE: "Le service P1 ne répond pas.",
  UWG_UNREACHABLE: "Le graphe universel ne répond pas.", MACHINE_NAME_AND_HOST_REQUIRED: "Indiquez un nom et une adresse valide.", SSH_DESTINATION_INVALID: "Destination SSH non valide.", CLIP_BOUNDS_INVALID: "Indiquez le début et la fin au format 00:00:00.", EXPRESSION_INVALID: "Expression non reconnue (variables d’une lettre, fonctions usuelles).",
};
export const why = (e: unknown) => { const m = e instanceof Error ? e.message : "Demande impossible"; if (/^(Failed to fetch|NetworkError|Load failed)/.test(m)) return "Le gestionnaire local ne répond pas."; return REASONS[m] || REASONS[m.split(":")[0]] || m; };

/** Deux vues qui lisent la même adresse au même moment partagent une seule demande. Rien n'est gardé après la réponse. */
const enCours = new Map<string, Promise<unknown>>();
const lire = <T,>(path: string): Promise<T> => { const p = enCours.get(path); if (p) return p as Promise<T>; const n = get<T>(path).finally(() => enCours.delete(path)); enCours.set(path, n); return n; };

/** Lecture répétée, suspendue quand l'onglet n'est pas affiché. Une erreur conserve la dernière valeur et le dit. */
export function usePoll<T = Any>(path: string | null, every = 0) {
  const { active } = useContext(TabContext);
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(!!path); const [at, setAt] = useState(0); // date de la dernière réponse reçue, en secondes
  const [turn, setTurn] = useState(0);
  const last = useRef(""); const tour = useRef(0);
  const refresh = useCallback(() => setTurn((n) => n + 1), []);
  useEffect(() => {
    if (!path || (!active && last.current === path)) return;
    let on = true, timer = 0, force = turn !== tour.current; tour.current = turn; // une relecture demandée après un geste ne reprend pas une réponse partie avant lui
    if (last.current !== path) { setData(undefined); setLoading(true); last.current = path; }
    const run = async () => {
      try { const v = await (force ? get<T>(path) : lire<T>(path)); force = false; if (on) { setData(v); setError(""); setAt(Date.now() / 1000); } }
      catch (e) { if (on) setError(why(e)); }
      if (on) { setLoading(false); if (every) timer = window.setTimeout(run, document.hidden ? every * 4 : every); }
    };
    void run();
    return () => { on = false; clearTimeout(timer); };
  }, [path, every, active, turn]);
  return { data, error, loading, at, refresh };
}

/** État d'une vue (filtre, tri, brouillon, onglet interne), propre à l'onglet ou au panneau. Côté Fondateur il survit à la fermeture d'Obsidia. */
export function useViewState<T>(key: string, initial: T): [T, (v: T) => void] {
  const { id, durable } = useContext(TabContext); const box = durable ? localStorage : sessionStorage;
  const k = `obsidia.view.${id}.${key}`;
  const [value, set] = useState<T>(() => { try { const s = box.getItem(k); return s ? JSON.parse(s) : initial; } catch { return initial; } });
  return [value, (v) => { set(v); try { box.setItem(k, JSON.stringify(v)); } catch { /* stockage plein */ } }];
}

export function useStored<T>(key: string, initial: T): [T, (v: T) => void] {
  const [value, set] = useState<T>(() => { try { const s = localStorage.getItem(key); return s ? JSON.parse(s) : initial; } catch { return initial; } });
  return [value, (v) => { set(v); try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* stockage plein */ } }];
}

export const bytes = (n?: number | null) => { if (n == null) return "inconnu"; const u = ["o", "Ko", "Mo", "Go", "To"]; let i = 0; while (n >= 1024 && i < 4) { n /= 1024; i++; } return `${n >= 100 || i === 0 ? Math.round(n) : n.toFixed(1).replace(".", ",")} ${u[i]}`; };
export const when = (t?: number | string | null) => { if (!t) return "inconnu"; const d = new Date(typeof t === "number" ? t * 1000 : t); return isNaN(+d) ? "inconnu" : d.toLocaleString("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", ...(d.getFullYear() !== new Date().getFullYear() ? { year: "numeric" } : {}) }); };
export const ago = (t?: number | null) => { if (!t) return "inconnu"; const s = Date.now() / 1000 - t; return s < 60 ? "à l’instant" : s < 3600 ? `il y a ${Math.floor(s / 60)} min` : s < 86400 ? `il y a ${Math.floor(s / 3600)} h` : when(t); };
export const num = (n?: number | null) => (n == null ? "inconnu" : n.toLocaleString("fr-FR"));
export const q = encodeURIComponent;
export const baseName = (p: string) => p.replace(/[\\/]+$/, "").split(/[\\/]/).pop() || p;
