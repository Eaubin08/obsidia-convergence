export type Node = { id: string; label: string; to?: string; children?: Node[]; hint?: string };
export type Crumb = { label: string; to?: string };

const flat = (nodes: Node[], trail: Node[] = []): Array<{ node: Node; trail: Node[] }> => nodes.flatMap((n) => [{ node: n, trail }, ...flat(n.children || [], [...trail, n])]);

/** Rubrique la plus précise pour une adresse : les paramètres exigés par la rubrique doivent être présents. */
export function locate(tree: Node[], path: string) {
  const [p, s = ""] = path.split("?"); const have = new URLSearchParams(s);
  let best: { node: Node; trail: Node[] } | undefined; let score = -1;
  for (const e of flat(tree)) {
    if (!e.node.to) continue;
    const [np, ns = ""] = e.node.to.split("?");
    if (np !== p) continue;
    const need = [...new URLSearchParams(ns)];
    if (need.every(([k, v]) => have.get(k) === v) && need.length > score) { best = e; score = need.length; }
  }
  return best;
}
export const allNodes = flat;
