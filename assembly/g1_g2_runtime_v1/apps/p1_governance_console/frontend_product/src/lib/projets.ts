/** Page d'un projet : son organe s'il en a un, sinon sa fiche dans la carte des projets. */
const INSIDE = ["world-physique", "world-images", "oxygene", "builder", "capability-pilot", "router", "millenaire", "preuves"];
export const projectPath = (id: string) => (INSIDE.includes(id) ? `/stack/projet/${id}` : `/carte/${id}`);
