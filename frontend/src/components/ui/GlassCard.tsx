import type { ReactNode } from "react";
export function GlassCard({ title, eyebrow, value, children, className = "" }: {
  title?: string; eyebrow?: string; value?: ReactNode; children?: ReactNode; className?: string;
}) {
  return (
    <section className={`glass-card ${className}`}>
      {(title || eyebrow || value) && (
        <header className="card-heading">
          <div>{eyebrow && <span>{eyebrow}</span>}{title && <h3>{title}</h3>}</div>
          {value !== undefined && <strong>{value}</strong>}
        </header>
      )}
      {children}
    </section>
  );
}
