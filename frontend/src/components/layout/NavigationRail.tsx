import type { LucideIcon } from "lucide-react";
export function NavigationRail<T extends string>({
  tabs, active, onChange,
}: {
  tabs: readonly (readonly [T, string, LucideIcon])[];
  active: T;
  onChange: (value: T) => void;
}) {
  return (
    <nav className="nav-rail glass-panel">
      {tabs.map(([id, label, Icon]) => (
        <button key={id} className={active === id ? "active" : ""} onClick={() => onChange(id)}>
          <Icon size={19} /><span>{label}</span>
        </button>
      ))}
    </nav>
  );
}
