import { useLocation } from "react-router-dom";
import { ConnexionsPage } from "../features/metier";

/** Chargé à part : le gestionnaire de connexions embarque les formulaires OAuth, MCP et API. */
export default function MetierRoutes(_: { name: string }) { const { search } = useLocation(); return <ConnexionsPage key={search} params={new URLSearchParams(search)} />; }
