import { createContext, useContext, useEffect } from "react";
import { createPortal } from "react-dom";
import { TabContext } from "./tabs";

export type Slots = { explorer: HTMLElement | null; inspector: HTMLElement | null; use: (slot: "explorer" | "inspector", delta: number) => void };
export const SlotContext = createContext<Slots>({ explorer: null, inspector: null, use: () => {} });

function Slot({ name, children }: { name: "explorer" | "inspector"; children: React.ReactNode }) {
  const slots = useContext(SlotContext);
  const { active } = useContext(TabContext);
  const { use } = slots;
  useEffect(() => { if (!active) return; use(name, 1); return () => use(name, -1); }, [active, name, use]);
  const target = slots[name];
  return active && target ? createPortal(children, target) : null;
}
/** Explorateur contextuel : contenu propre à la rubrique affichée. */
export const Explorer = ({ children }: { children: React.ReactNode }) => <Slot name="explorer">{children}</Slot>;
/** Inspecteur : propriétés, capacités et activité de l'objet sélectionné. */
export const Inspector = ({ children }: { children: React.ReactNode }) => <Slot name="inspector">{children}</Slot>;
