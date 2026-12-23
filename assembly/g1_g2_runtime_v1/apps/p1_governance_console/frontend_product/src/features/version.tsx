import { type Any, usePoll, when } from "../shared/api";
import { Btn, Note, Props, State } from "../shared/ui";
import { rust } from "../shared/runtime";

declare const __OBSIDIA_UI__: { release: string; commit: string; built: string };
export const UI = __OBSIDIA_UI__;
/** L'interface et l'hôte portent chacun leur nom : une différence se voit au lieu de se deviner. */
export function useVersion() { const h = usePoll<Any>(rust() ? "/api/ws/host" : null, 60000); return { h, same: !h.data || h.data.release === UI.release }; }
/** Un hôte plus ancien ne connaît pas la carte des projets : le dire vaut mieux qu'une erreur technique. */
export const Obsolete = ({ s }: { s: { error: string; data?: unknown } }) => { const { h, same } = useVersion(); return s.error && !s.data && h.data && !same ? <Note tone="warn">Le gestionnaire local ouvert est {h.data.release ? `en version ${h.data.release}` : `la version ${h.data.version}, plus ancienne`}. Fermez Obsidia puis rouvrez-la pour utiliser {UI.release}.</Note> : null; };
export function VersionCard() {
  const { h, same } = useVersion(); const d = h.data; const file = [...document.querySelectorAll("script[src]")].map((x) => x.getAttribute("src")!.split("/").pop()).find((x) => /^index-/.test(x || "")); const text = d && [`Interface ${UI.release} ${UI.commit} ${file || ""}`, `Gestionnaire ${d.release || "ancien"} ${d.version} ${d.commit || ""}`, `Programme ${d.exe || "inconnu"}`, `Port ${d.port}, processus ${d.pid}`].join("\n");
  return <section className="wide"><h2>Version utilisée</h2><State s={h} what="Version" />{d && !same && <Note tone="warn">L’interface et le gestionnaire local n’ont pas la même version. Fermez Obsidia puis rouvrez-la.</Note>}<Props rows={[["Interface", `${UI.release}, sources ${UI.commit}, construite le ${when(Date.parse(UI.built) / 1000)}`], ["Fichier d’interface", file], ["Gestionnaire local", d ? `${d.release || "version antérieure à UI-R05"}, ${d.version}, sources ${d.commit || "non indiquées"}` : rust() ? undefined : "ancien serveur Python"], ["Programme lancé", d?.exe], ["Dossier de l’interface", d?.dist], ["Dossier du service P1", d?.root], ["Ports", d && `Obsidia ${d.port}, service P1 ${d.p1_port || "en veille"}`], ["Démarré", d && `${when(d.started_at)}, processus ${d.pid}`]]} />{text && <Btn onClick={() => void navigator.clipboard.writeText(text)}>Copier ces informations</Btn>}</section>;
}
