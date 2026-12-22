/** Moteur qui sert la page. « python » : retour arrière R02, les fonctions propres à l'hôte Rust sont masquées, jamais simulées. */
export const runtime: { engine: "rust" | "python" } = { engine: "python" };
export const rust = () => runtime.engine === "rust";
export const lite = () => localStorage.getItem("obsidia.lite") === "true";
