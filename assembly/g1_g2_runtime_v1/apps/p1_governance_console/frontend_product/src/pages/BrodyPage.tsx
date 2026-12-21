import { ChatSpace } from "../components/ChatSpace";

// Espace Brody : comprendre et discuter. Brody répond (mémoire, sources) et ne décide jamais ; Qwen n'intervient qu'en secours.
export function BrodyPage() {
  return <ChatSpace scope="brody" title="Brody" lead="Discutez avec Brody : il cherche dans la mémoire d’Obsidia, raisonne, cite ses sources et dit quand il ne sait pas. Il comprend et propose ; il ne décide ni n’exécute rien."
    abilities={[{ group: "Comprendre le projet", items: ["Que sais-tu de KX108 et de son autorité de décision ?", "Comment fonctionne Sigma ?", "Qui est Brody ?"] },
      { group: "Mémoire", items: ["Que dit la mémoire sur le routeur Brody ?", "Que sais-tu des preuves Lean du noyau ?"] }]} />;
}
