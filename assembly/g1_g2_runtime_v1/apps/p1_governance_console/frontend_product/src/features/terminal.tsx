import { useContext, useEffect, useRef, useState } from "react";
import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import "@xterm/xterm/css/xterm.css";
import { TabContext } from "../shell/tabs";

/** Terminal réel : l'affichage se reconnecte au processus tenu par le serveur, il ne le relance jamais. */
export function LiveTerminal({ sid, alive, onEnd }: { sid: string; alive: boolean; onEnd?: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const { active } = useContext(TabContext);
  const [link, setLink] = useState<"connexion" | "relié" | "coupé" | "terminé">("connexion");
  const term = useRef<Terminal | null>(null); const fit = useRef<FitAddon | null>(null);
  const end = useRef(onEnd); end.current = onEnd;
  useEffect(() => {
    if (!box.current) return;
    const t = new Terminal({ fontFamily: '"Cascadia Mono",Consolas,monospace', fontSize: Number(localStorage.getItem("obsidia.term.size")) || 13, scrollback: 20000, cursorBlink: true, allowProposedApi: true, windowsPty: { backend: "conpty", buildNumber: 26300 }, theme: { background: "#0c0d10", foreground: "#e4e4e8", cursor: "#d8b15c", selectionBackground: "#4a4027" } });
    const f = new FitAddon(); t.loadAddon(f); t.open(box.current); term.current = t; fit.current = f;
    let socket: WebSocket | null = null, stopped = false, tries = 0, timer = 0;
    const send = (m: object) => { if (socket?.readyState === 1) socket.send(JSON.stringify(m)); };
    const size = () => { if (box.current && box.current.offsetWidth > 40 && box.current.offsetHeight > 40) { f.fit(); send({ t: "r", c: t.cols, r: t.rows }); } };
    const connect = () => {
      socket = new WebSocket(`${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/api/ws/terminal/${sid}`);
      socket.onopen = () => { tries = 0; t.reset(); setLink("relié"); size(); };
      socket.onmessage = (e) => { const m = JSON.parse(e.data as string); if (m.t === "o") t.write(m.d); else if (m.t === "end") { stopped = true; setLink("terminé"); end.current?.(); } };
      socket.onclose = () => { if (stopped) return; setLink("coupé"); tries++; timer = window.setTimeout(connect, Math.min(8000, 500 * 2 ** tries)); };
    };
    connect();
    const input = t.onData((d) => send({ t: "i", d }));
    // Copier avec Ctrl+C si du texte est sélectionné ; sinon Ctrl+C va au programme. Les raccourcis de l'enveloppe restent actifs.
    t.attachCustomKeyEventHandler((e) => {
      if (e.type !== "keydown") return true;
      if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === "c" && t.hasSelection()) { void navigator.clipboard.writeText(t.getSelection()); t.clearSelection(); return false; }
      if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === "v") return false;
      return !(e.altKey && ["ArrowLeft", "ArrowRight", "1", "2", "3", "i"].includes(e.key)) && !(e.ctrlKey && e.key.toLowerCase() === "k");
    });
    const ro = new ResizeObserver(() => size()); ro.observe(box.current);
    return () => { stopped = true; clearTimeout(timer); ro.disconnect(); input.dispose(); socket?.close(); t.dispose(); term.current = null; };
  }, [sid]);
  useEffect(() => { if (active) requestAnimationFrame(() => { try { if (box.current && box.current.offsetWidth > 40) fit.current?.fit(); } catch { /* non affiché */ } term.current?.focus(); }); }, [active]);
  return <div className="ob-term"><div className="ob-term-box" ref={box} />{(link !== "relié" || !alive) && <div className="ob-term-state" role="status">{link === "terminé" || !alive ? "Session terminée : dernière sortie conservée." : link === "coupé" ? "Affichage coupé du serveur. Le processus n’est pas relancé ; reconnexion en cours…" : "Connexion au terminal…"}</div>}</div>;
}
