import { createContext, useContext, useEffect, useRef } from "react";
import type { Any } from "../shared/api";
export type Kind = { id: string; label: string; agent: boolean; present: boolean; modes: string[]; resume: boolean; origin?: string; path?: string };
export type LiveData = { telemetry?: Any; sessions: Any[]; interventions: { action: number; alert: number; info: number; latest: Any[] }; p1?: string; error: string; at: number; refresh: () => void; kinds: Kind[]; reloadKinds: () => void; watch: (path: string, fn: () => void) => () => void };
export const LiveContext = createContext<LiveData>({ sessions: [], interventions: { action: 0, alert: 0, info: 0, latest: [] }, error: "", at: 0, refresh: () => {}, kinds: [], reloadKinds: () => {}, watch: () => () => {} });
export const useLive = () => useContext(LiveContext);
export type LaunchPreset = { kind?: string; cwd?: string; project_id?: string; mission_id?: string; prompt?: string; title?: string; resume?: string; attach?: string; native_id?: string; destination?: string };
export type AskContext = { label: string; paths?: string[]; text?: string; cwd?: string; project_id?: string };
/** `launch` ouvre le formulaire complet ; `quick` lance tout de suite l'outil dans le dossier et l'affiche dans la zone de terminaux. */
export const ActionsContext = createContext<{ launch: (p?: LaunchPreset) => void; ask: (c: AskContext) => void; quick: (kind: string, cwd: string, p?: LaunchPreset & { where?: "tab" | "h" | "v"; near?: string }) => void }>({ launch: () => {}, ask: () => {}, quick: () => {} });
export const useActions = () => useContext(ActionsContext);
/** Appelle `fn` quand Windows signale un changement dans le dossier affiché. */
export function useWatch(path: string, fn: () => void) { const { watch } = useLive(); const f = useRef(fn); f.current = fn; useEffect(() => (path ? watch(path, () => f.current()) : undefined), [path, watch]); }
