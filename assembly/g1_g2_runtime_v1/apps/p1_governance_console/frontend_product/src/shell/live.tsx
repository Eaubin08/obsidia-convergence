import { createContext, useContext } from "react";
import type { Any } from "../shared/api";
export type LiveData = { telemetry?: Any; sessions: Any[]; interventions: { action: number; alert: number; info: number; latest: Any[] }; error: string; at: number; refresh: () => void };
export const LiveContext = createContext<LiveData>({ sessions: [], interventions: { action: 0, alert: 0, info: 0, latest: [] }, error: "", at: 0, refresh: () => {} });
export const useLive = () => useContext(LiveContext);
export type LaunchPreset = { kind?: string; cwd?: string; project_id?: string; mission_id?: string; prompt?: string; title?: string; resume?: string; attach?: string; native_id?: string; destination?: string };
export type AskContext = { label: string; paths?: string[]; text?: string; cwd?: string; project_id?: string };
export const ActionsContext = createContext<{ launch: (p?: LaunchPreset) => void; ask: (c: AskContext) => void }>({ launch: () => {}, ask: () => {} });
export const useActions = () => useContext(ActionsContext);
