import { NavLink } from "react-router-dom";

import { useAccount } from "./auth.js";
import { adminWorkspace } from "./api.js";

const tabs = [
  { to: "/support", label: "Dashboard", end: true },
  { to: "/support/tickets", label: "All tickets" },
  { to: "/support/review", label: "Review queue" },
  { to: "/support/incidents", label: "Incidents" },
  { to: "/support/publications", label: "Publications" },
];

export function SupportTabs() {
  const user = useAccount();
  if (adminWorkspace || !user?.capabilities?.read_all_tickets) return null;
  return (
    <nav aria-label="Support tools" className="support-tabs mb-5 flex flex-wrap gap-1.5 rounded-xl bg-neutral-50 p-1.5">
      {tabs.map((tab) => (
        <NavLink key={tab.to} end={tab.end} to={tab.to}
          className="inline-flex min-h-[40px] items-center rounded-lg px-3 py-1.5 text-sm font-medium text-neutral-600 hover:bg-[#efefef] hover:text-[#171717]">
          {tab.label}
        </NavLink>
      ))}
    </nav>
  );
}
