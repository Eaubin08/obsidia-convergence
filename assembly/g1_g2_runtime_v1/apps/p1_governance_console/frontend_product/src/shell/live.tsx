import { createContext, useContext, useEffect, useMemo, useRef } from "react";
import type { Any } from "../shared/api";
import { EspaceContext } from "./tabs";
export type Kind = { id: string; label: string; agent: boolean; present: boolean; modes: string[]; resume: boolean; origin?: string; path?: string };
export type LiveData = { telemetry?: Any; sessions: Any[]; interventions: { action: number; alert: number; info: number; latest: Any[] }; p1?: string; error: string; at: number; refresh: () => void; kinds: Kind[]; reloadKinds: () => void; watch: (path: string, fn: () => void) => () => void };
export const LiveContext = createContext<LiveData>({ sessions: [], interventions: { action: 0, alert: 0, info: 0, latest: [] }, error: "", at: 0, refresh: () => {}, kinds: [], reloadKinds: () => {}, watch: () => () => {} });
export const useLive = () => useContext(LiveContext);
export type LaunchPreset = { kind?: string; cwd?: string; project_id?: string; mission_id?: string; prompt?: string; title?: string; resume?: string; attach?: string; native_id?: string; destination?: string };
export type AskContext = { label: string; paths?: string[]; text?: string; cwd?: string; project_id?: string };
type Rapide = LaunchPreset & { where?: "tab" | "h" | "v"; near?: string };
/** Dernier argument : l'espace qui a fait la demande. La session rejoint cet espace même si l'on en a changé pendant le lancement. */
export const ActionsContext = createContext<{ launch: (p: LaunchPreset | undefined, espace: string) => void; ask: (c: AskContext, espace: string) => void; quick: (kind: string, cwd: string, p: Rapide | undefined, espace: string) => void }>({ launch: () => {}, ask: () => {}, quick: () => {} });
/** `launch` ouvre le formulaire complet ; `quick` lance tout de suite l'outil dans le dossier et l'affiche dans la zone de terminaux. */
export const useActions = () => { const a = useContext(ActionsContext); const e = useContext(EspaceContext)?.id || ""; return useMemo(() => ({ launch: (p?: LaunchPreset) => a.launch(p, e), ask: (c: AskContext) => a.ask(c, e), quick: (kind: string, cwd: string, p?: Rapide) => a.quick(kind, cwd, p, e), /** Même geste, pour un espace nommé. */ quickDans: (espace: string, kind: string, cwd: string, p?: Rapide) => a.quick(kind, cwd, p, espace) }), [a, e]); };
/** Appelle `fn` quand Windows signale un changement dans le dossier affiché. */
export function useWatch(path: string, fn: () => void) { const { watch } = useLive(); const f = useRef(fn); f.current = fn; useEffect(() => (path ? watch(path, () => f.current()) : undefined), [path, watch]); }
