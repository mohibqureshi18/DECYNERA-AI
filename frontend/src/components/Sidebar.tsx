import { NavLink } from "react-router-dom";
import {
  BarChart3,
  Users,
  Lightbulb,
  History,
  Megaphone,
  FileText,
  CalendarCheck,
  Upload,
  type LucideIcon,
} from "lucide-react";

type Item = { to: string; label: string; icon: LucideIcon; secondary?: boolean };

const sections: { heading: string; items: Item[] }[] = [
  {
    heading: "Intelligence",
    items: [
      { to: "/", label: "Business Intelligence", icon: BarChart3 },
      { to: "/customers", label: "Customer Intelligence", icon: Users },
      { to: "/recommendations", label: "Next Best Action", icon: Lightbulb },
      { to: "/campaigns", label: "Campaign Optimization", icon: Megaphone, secondary: true },
      { to: "/content", label: "Content Strategy", icon: FileText, secondary: true },
      { to: "/planning", label: "Business Planning", icon: CalendarCheck, secondary: true },
    ],
  },
  {
    heading: "Workflow",
    items: [
      { to: "/decisions", label: "Decision History", icon: History },
      { to: "/data", label: "Data Upload", icon: Upload },
    ],
  },
];

export default function Sidebar() {
  return (
    <aside className="flex w-64 shrink-0 flex-col bg-brand-900 text-indigo-100">
      <div className="px-6 py-6">
        <div className="text-lg font-semibold tracking-wide text-white">DECYNERA AI</div>
        <div className="text-xs text-indigo-300">Your Software. Now It Thinks Ahead.</div>
      </div>
      <nav className="flex-1 space-y-6 px-3">
        {sections.map((s) => (
          <div key={s.heading}>
            <div className="px-3 pb-2 text-[11px] font-medium uppercase tracking-wider text-indigo-400">
              {s.heading}
            </div>
            <ul className="space-y-1">
              {s.items.map(({ to, label, icon: Icon, secondary }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end={to === "/"}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
                        isActive ? "bg-white/10 text-white" : "hover:bg-white/5"
                      }`
                    }
                  >
                    <Icon size={16} />
                    <span className="flex-1">{label}</span>
                    {secondary && <span className="text-[10px] text-indigo-400">later</span>}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className="px-6 py-4 text-xs text-indigo-400">v0.3.2 · BI and customers</div>
    </aside>
  );
}
