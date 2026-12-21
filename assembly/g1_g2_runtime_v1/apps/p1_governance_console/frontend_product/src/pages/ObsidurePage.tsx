import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { Button, Panel } from "../components/ui";
import { ChatSpace } from "../components/ChatSpace";
import { LabCard } from "./PilotPage";

type Ws = { root: string; files: string[]; history: string[]; has_changes: boolean };

// Espace Obsidure : construire et réparer. Tout s'écrit dans l'espace de travail, après votre confirmation.
export function ObsidurePage() {
  const [ws, setWs] = useState<Ws | null>(null); const [open, setOpen] = useState(""); const [code, setCode] = useState("");
  const load = () => api<Ws>("/api/v16/workspace?environment=FOUNDER").then(setWs).catch(() => undefined);
  useEffect(() => { void load(); const t = window.setInterval(() => void load(), 4000); return () => window.clearInterval(t); }, []);
  async function view(path: string) { setOpen(path); setCode((await api<{ text: string }>(`/api/v16/workspace/file?path=${encodeURIComponent(path)}&environment=FOUNDER`)).text); }
  return <>
    <ChatSpace scope="obsidure" title="Obsidure" lead="Décrivez ce que vous voulez construire : Obsidure prépare le code, vous le voyez, vous appliquez, vous gardez ou vous annulez. Tout s’écrit dans votre espace de travail, jamais ailleurs."
      placeholder="Ex. : Crée une classe Client avec nom, age:int dans src/client.py"
      abilities={[{ group: "Créer", items: ["Crée une classe Client avec nom, age:int dans src/client.py"] },
        { group: "Modifier", items: ["Ajoute un champ email à Client dans src/client.py", "Ajoute une fonction total(a:int, b:int) -> int dans src/calcul.py"] },
        { group: "Laboratoire", items: ["Rejoue les tests de CAP-OBS-03", "Importe le dépôt Eaubin08/obsidia-unified"] }]} />
    <div className="atelier-simple">
      <Panel title="Mon espace de travail" description={ws ? ws.root : "Dossier réel sur ce PC"}>
        {ws && ws.files.length ? <div className="row">{ws.files.map((f) => <Button key={f} variant={open === f ? "primary" : "secondary"} onClick={() => void view(f)}>{f}</Button>)}</div> : <small>Vide pour l’instant.</small>}
        {open ? <pre className="code-preview">{code}</pre> : null}
        {ws?.history.length ? <details className="cap-details"><summary>Ce qui a été gardé</summary>{ws.history.map((h, i) => <small key={i}>{h}</small>)}</details> : null}
      </Panel>
      <LabCard />
    </div>
  </>;
}
