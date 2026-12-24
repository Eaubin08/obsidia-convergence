import { createContext, lazy, Suspense, useContext, useEffect, useMemo, useState } from "react";
import { BrowserRouter } from "react-router-dom";
import { type Environment, get, post } from "./lib/api";
import { Shell } from "./shell/Shell";

const Classic = lazy(() => import("./Classic"));
/** L’enveloppe historique garde l’adresse du navigateur ; le bureau Obsidia donne un routeur à chaque onglet et panneau. */
const ProductShell = () => <BrowserRouter basename="/product"><Classic /></BrowserRouter>;

type EnvironmentContextValue = { environment: Environment; setEnvironment: (environment: Environment) => void };
const EnvironmentContext = createContext<EnvironmentContextValue | null>(null);
export function useEnvironment() {
  const value = useContext(EnvironmentContext);
  if (!value) throw new Error("EnvironmentContext unavailable");
  return value;
}


export function App() {
  const [environment, setEnvironmentState] = useState<Environment>(() => localStorage.getItem("obsidia.product.environment") === "FOUNDER" ? "FOUNDER" : "CLIENT");
  const setEnvironment = (value: Environment) => {
    localStorage.setItem("obsidia.product.environment", value);
    setEnvironmentState(value);
  };
  const context = useMemo(() => ({ environment, setEnvironment }), [environment]);

  const classic = localStorage.getItem("obsidia.shell") === "classic";
  return <EnvironmentContext.Provider value={context}><Suspense fallback={<div className="ob-gate"><p>Ouverture…</p></div>}><FounderGate>{classic ? <><button type="button" className="ob-back" onClick={() => { localStorage.removeItem("obsidia.shell"); window.location.reload(); }}>Revenir au bureau Obsidia</button><ProductShell /></> : <Shell key={environment} />}</FounderGate></Suspense></EnvironmentContext.Provider>;
}

/** Le sélecteur d'espace n'ouvre aucun droit : le serveur vérifie la clé et refuse les routes du Fondateur sans elle. */
function FounderGate({ children }: { children: React.ReactNode }) {
  const { environment, setEnvironment } = useEnvironment();
  const [state, setState] = useState<{ enforced: boolean; founder: boolean } | null>(null);
  const [key, setKey] = useState(""); const [error, setError] = useState("");
  const open = async (value: string) => { setError(""); try { await post("/api/access/open", { key: value }); setKey(""); setState({ enforced: true, founder: true }); return true; } catch (e) { setError((e as Error).message === "FOUNDER_KEY_REFUSED" ? "Cette clé n’est pas la bonne." : (e as Error).message); return false; } };
  useEffect(() => {
    const link = /^#acces=(.+)$/.exec(window.location.hash);
    if (link) window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
    void (async () => {
      if (link && await open(decodeURIComponent(link[1]))) { setEnvironment("FOUNDER"); return; }
      try { setState(await get("/api/access/state")); } catch (e) { setError((e as Error).message); setState({ enforced: true, founder: false }); }
    })();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  if (!state) return <div className="ob-gate"><p>Ouverture…</p></div>;
  if (environment === "FOUNDER" && state.enforced && !state.founder) return <div className="ob-gate"><form onSubmit={(e) => { e.preventDefault(); void open(key); }}><div className="ob-brand" aria-hidden>O<i>.</i></div><h1>Espace Fondateur</h1><p>Entrez la clé locale. Le raccourci Obsidia l’ouvre directement.</p><input type="password" autoFocus autoComplete="off" aria-label="Clé locale" value={key} onChange={(e) => setKey(e.target.value)} />{error && <p role="alert">{error}</p>}<button className="ob-btn primary">Ouvrir</button><button type="button" className="ob-btn quiet" onClick={() => setEnvironment("CLIENT")}>Aller à l’espace P1 Client</button></form></div>;
  // Serveur lancé sans clé locale : les services du poste de travail n'existent pas, l'enveloppe historique reste servie.
  return state.enforced ? <>{children}</> : <ProductShell />;
}
