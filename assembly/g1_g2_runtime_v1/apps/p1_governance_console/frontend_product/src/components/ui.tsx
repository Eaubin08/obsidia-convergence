import { useState } from "react";
import { AlertCircle, CheckCircle2, ChevronDown, CircleHelp, Info, LoaderCircle, ShieldCheck, X } from "lucide-react";

export type PageHelp = { purpose: string; steps: string[]; note?: string };

export function PageHeader({ eyebrow, title, description, action, help }: { eyebrow?: string; title: string; description?: string; action?: React.ReactNode; help?: PageHelp }) {
  const storageKey = `obsidia.howto.closed.${title}`;
  const [open, setOpen] = useState(() => { try { return localStorage.getItem(storageKey) !== "1"; } catch { return true; } });
  const toggle = (value: boolean) => { setOpen(value); try { localStorage.setItem(storageKey, value ? "0" : "1"); } catch { /* ignoré */ } };
  return <>
    <header className="page-header"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{description && <p>{description}</p>}</div>{action && <div className="page-header-actions">{action}</div>}</header>
    {help && (open
      ? <aside className="howto" aria-label="À quoi sert cette page"><div className="howto-head"><strong>À quoi sert cette page ?</strong><button type="button" className="button button-ghost" onClick={() => toggle(false)}>Masquer</button></div><p>{help.purpose}</p><ol>{help.steps.map((step) => <li key={step}>{step}</li>)}</ol>{help.note && <p className="howto-note">{help.note}</p>}</aside>
      : <button type="button" className="howto-reopen" onClick={() => toggle(true)}><CircleHelp size={14} /> À quoi sert cette page ?</button>)}
  </>;
}

export function Advanced({ title, children }: { title: string; children: React.ReactNode }) {
  return <details className="advanced-block"><summary>{title}</summary><div className="advanced-body">{children}</div></details>;
}

export function Panel({ title, description, action, children, className = "" }: { title?: string; description?: string; action?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return <section className={`panel ${className}`}><div className="panel-content">{(title || description || action) && <div className="panel-head"><div>{title && <h2>{title}</h2>}{description && <p>{description}</p>}</div>{action}</div>}{children}</div></section>;
}

export function Badge({ children, tone = "neutral" }: { children: React.ReactNode; tone?: "neutral" | "green" | "amber" | "red" | "blue" }) {
  return <span className={`badge badge-${tone}`}><span className="badge-dot" />{children}</span>;
}

export function Button({ children, variant = "primary", busy = false, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger"; busy?: boolean }) {
  return <button className={`button button-${variant}`} disabled={props.disabled || busy} {...props}>{busy && <LoaderCircle className="spin" size={15} />}{children}</button>;
}

export function InlineNotice({ children, tone = "info" }: { children: React.ReactNode; tone?: "info" | "success" | "error" | "warning" }) {
  const Icon = tone === "success" ? CheckCircle2 : tone === "error" ? AlertCircle : Info;
  return <div className={`notice notice-${tone}`} role={tone === "error" ? "alert" : "status"}><Icon size={17} /><div>{children}</div></div>;
}

export function FormError({ children }: { children?: React.ReactNode }) {
  return children ? <div className="form-error" role="alert">{children}</div> : null;
}

export function Loading({ label = "Chargement…" }: { label?: string }) {
  return <div className="loading"><LoaderCircle className="spin" size={18} />{label}</div>;
}

export function EmptyState({ title, description, action }: { title: string; description: string; action?: React.ReactNode }) {
  return <div className="empty-state"><div className="empty-icon"><CircleHelp size={21} /></div><h3>{title}</h3><p>{description}</p>{action}</div>;
}

export function HelpTip({ children }: { children: React.ReactNode }) {
  return <span className="help-tip" title={String(children)}><CircleHelp size={14} /></span>;
}

export function EvidenceButton({ label = "Voir les détails techniques", proof }: { label?: string; proof: unknown }) {
  const [open, setOpen] = useState(false);
  return <><button type="button" className="button button-ghost" onClick={() => setOpen(true)}><ShieldCheck size={15} />{label}</button>{open && <div className="modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setOpen(false); }}><section className="modal evidence-modal" role="dialog" aria-modal="true" aria-label="Preuve et détails"><header className="modal-header"><div><div className="eyebrow">À la demande</div><h2>Détails techniques</h2></div><button className="icon-button" onClick={() => setOpen(false)} aria-label="Fermer"><X size={18} /></button></header><pre className="evidence-code">{JSON.stringify(proof, null, 2)}</pre></section></div>}</>;
}

export function Dialog({ open, onClose, title, description, children }: { open: boolean; onClose: () => void; title: string; description?: string; children: React.ReactNode }) {
  if (!open) return null;
  return <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><section className="modal" role="dialog" aria-modal="true" aria-label={title}><header className="modal-header"><div><div className="eyebrow">ASSISTANT DE CONFIGURATION</div><h2>{title}</h2>{description && <p className="muted">{description}</p>}</div><button className="icon-button" type="button" onClick={onClose} aria-label="Fermer"> <X size={18} /></button></header>{children}</section></div>;
}

export function SelectField({ label, help, children, ...props }: React.SelectHTMLAttributes<HTMLSelectElement> & { label: string; help?: string }) {
  return <label className="field"><span className="field-label">{label}{help && <HelpTip>{help}</HelpTip>}</span><span className="select-wrap"><select {...props}>{children}</select><ChevronDown size={16} /></span></label>;
}

export function TextField({ label, help, ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string; help?: string }) {
  return <label className="field"><span className="field-label">{label}{help && <HelpTip>{help}</HelpTip>}</span><input {...props} /></label>;
}

export function TextAreaField({ label, help, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; help?: string }) {
  return <label className="field"><span className="field-label">{label}{help && <HelpTip>{help}</HelpTip>}</span><textarea {...props} /></label>;
}
