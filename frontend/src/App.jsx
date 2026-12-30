import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";

import { AccountContext } from "./auth.js";
import { adminWorkspace, api, csrfToken, message } from "./api.js";

const NewTicket = lazy(() => import("./NewTicket.jsx").then((module) => ({ default: module.NewTicket })));
const Dashboard = lazy(() => import("./Dashboard.jsx").then((module) => ({ default: module.Dashboard })));
const TicketList = lazy(() => import("./TicketList.jsx"));
const TicketDetail = lazy(() => import("./Tickets.jsx").then((module) => ({ default: module.TicketDetail })));
const PublicationList = lazy(() => import("./Publications.jsx").then((module) => ({ default: module.PublicationList })));
const PublicationDetail = lazy(() => import("./Publications.jsx").then((module) => ({ default: module.PublicationDetail })));
const Editor = lazy(() => import("./Publications.jsx").then((module) => ({ default: module.Editor })));
const Incidents = lazy(() => import("./Incidents.jsx").then((module) => ({ default: module.Incidents })));
const IncidentDetail = lazy(() => import("./Incidents.jsx").then((module) => ({ default: module.IncidentDetail })));
const ReviewQueue = lazy(() => import("./TicketReview.jsx").then((module) => ({ default: module.ReviewQueue })));
const TicketReview = lazy(() => import("./TicketReview.jsx").then((module) => ({ default: module.TicketReview })));

const pageTitles = [
  [/^\/tickets\/new$/, "Report an issue"],
  [/^\/tickets\//, "Ticket details"],
  [/^\/tickets$/, "My tickets"],
  [/^\/notices(?:\/|$)/, "Notices"],
  [/^\/reports(?:\/|$)/, "Reports"],
  [/^\/support\/tickets/, "Support tickets"],
  [/^\/support\/review/, "Duplicate review"],
  [/^\/support\/incidents/, "Incidents"],
  [/^\/support\/publications/, "Publications"],
  [/^\/support$/, "Support dashboard"],
];

function Workspace({ user, children }) {
  const { pathname, search } = useLocation();
  const content = useRef(null);
  const previousPath = useRef(pathname);

  useEffect(() => {
    const kind = new URLSearchParams(search).get("kind");
    const title = pathname.startsWith("/support/publications")
      ? (kind === "Report" ? "Reports" : "Notices")
      : pageTitles.find(([pattern]) => pattern.test(pathname))?.[1];
    document.title = title ? `${title} | Campus Helpdesk` : "Campus Helpdesk";
    if (pathname !== previousPath.current) content.current.focus();
    previousPath.current = pathname;
  }, [pathname, search]);

  return <main key={user.uuid + user.groups.join(",")} ref={content}
    id={adminWorkspace ? "workspace-content" : "content"}
    className={adminWorkspace ? "admin-workspace-content" : "mx-auto w-full max-w-[1180px] px-5 py-8 md:px-10 md:py-12"}
    tabIndex={-1}>
    <Suspense fallback={<p role="status">Loading page…</p>}>{children}</Suspense>
  </main>;
}

function AdminNavigation() {
  const navigate = useNavigate();
  const { pathname, search } = useLocation();

  useEffect(() => {
    const nav = document.querySelector(".overview-nav");
    if (!nav) return;
    function navigateWithinWorkspace(event) {
      const link = event.target.closest('a[href^="/admin/support/"]');
      if (!link || event.defaultPrevented || event.button !== 0
          || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      navigate(link.pathname.slice("/admin".length) + link.search);
    }
    nav.addEventListener("click", navigateWithinWorkspace);
    return () => nav.removeEventListener("click", navigateWithinWorkspace);
  }, [navigate]);

  useEffect(() => {
    const kind = new URLSearchParams(search).get("kind") || "Notice";
    for (const link of document.querySelectorAll('.overview-nav a[href^="/admin/support/"]')) {
      const route = link.pathname.slice("/admin".length);
      const linkKind = new URLSearchParams(link.search).get("kind");
      const ticketDetail = route === "/support/tickets" && pathname.startsWith("/tickets/");
      const current = ticketDetail || ((pathname === route || pathname.startsWith(route + "/"))
        && (!linkKind || kind === linkKind));
      if (current) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
  }, [pathname, search]);

  return null;
}

function MenuIcon({ name }) {
  return <span className="material-symbols-outlined menu-icon" aria-hidden="true">{name}</span>;
}

export function App() {
  const [user, setUser] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    function readProfile() {
      api.get("me/", { signal: controller.signal }).then(({ data }) => {
        setUser(data);
        setError("");
      }).catch((failure) => {
        if (controller.signal.aborted) return;
        setUser(null);
        if (!adminWorkspace && failure.response?.data?.error?.code === "admin_workspace_required") {
          window.location.replace("/admin/");
        } else if ([401, 403].includes(failure.response?.status)) {
          const next = window.location.pathname + window.location.search;
          const loginPath = adminWorkspace ? "/admin/login/" : "/accounts/login/";
          window.location.replace(`${loginPath}?next=${encodeURIComponent(next)}`);
        } else {
          setError(message(failure));
        }
      });
    }
    readProfile();
    window.addEventListener("focus", readProfile);
    window.addEventListener("campus-session-check", readProfile);
    return () => {
      controller.abort();
      window.removeEventListener("focus", readProfile);
      window.removeEventListener("campus-session-check", readProfile);
    };
  }, []);

  if (!user) {
    return <main className={adminWorkspace ? "admin-workspace-content" : "mx-auto max-w-xl px-6 py-16"}>
      {!adminWorkspace && <h1 className="text-2xl font-semibold">Campus Helpdesk</h1>}
      <p className="mt-3" role={error ? "alert" : "status"}>{error || "Loading your account…"}</p>
      {error && <button className="secondary mt-4" onClick={() => window.location.reload()}>Try again</button>}
    </main>;
  }

  const workspace =
    <Workspace user={user}>
      <Routes>
        <Route path="/" element={<Navigate to={user.capabilities.read_all_tickets ? "/support" : "/tickets"} replace />} />
        <Route path="/notices" element={<PublicationList kind="Notice"/>}/>
        <Route path="/reports" element={<PublicationList kind="Report"/>}/>
        <Route path="/notices/:id" element={<PublicationDetail kind="Notice"/>}/>
        <Route path="/reports/:id" element={<PublicationDetail kind="Report"/>}/>
        <Route path="/tickets" element={<TicketList />} />
        <Route path="/tickets/new" element={<NewTicket />} />
        <Route path="/tickets/:id" element={<TicketDetail />} />
        {user.capabilities.read_all_tickets && <>
          <Route path="/support" element={<Dashboard />} />
          <Route path="/support/tickets" element={<Dashboard tickets />} />
          <Route path="/support/publications" element={<PublicationList editor/>}/>
          <Route path="/support/publications/new" element={<Editor/>}/>
          <Route path="/support/publications/:id" element={<PublicationDetail editor/>}/>
          <Route path="/support/review" element={<ReviewQueue />} />
          <Route path="/support/review/:id" element={<TicketReview />} />
          <Route path="/support/incidents" element={<Incidents />} />
          <Route path="/support/incidents/:id" element={<IncidentDetail />} />
        </>}
        <Route path="*" element={<><h1>Page not found</h1><Link to={adminWorkspace ? "/support/tickets" : "/tickets"}>Back to tickets</Link></>} />
      </Routes>
    </Workspace>;

  if (adminWorkspace) {
    return <AccountContext.Provider value={user}>
      <a className="skip-link" href="#workspace-content">Skip to workspace content</a>
      <AdminNavigation />
      {workspace}
    </AccountContext.Provider>;
  }

  return <AccountContext.Provider value={user}><div className="min-h-screen md:grid md:grid-cols-[224px_minmax(0,1fr)]">
    <a className="skip-link" href="#content">Skip to content</a>
    <aside className="campus-sidebar flex flex-col gap-5 border-b p-5 md:min-h-screen md:border-r md:border-b-0">
      <Link to={user.capabilities.read_all_tickets ? "/support" : "/tickets"} className="self-start text-lg font-semibold tracking-tight">Campus Helpdesk</Link>
      <nav aria-label="Main navigation" className="flex flex-wrap gap-2 md:flex-col">
        <NavLink end to="/tickets"><MenuIcon name="confirmation_number" />My tickets</NavLink>
        <NavLink to="/notices"><MenuIcon name="campaign" />Notices</NavLink>
        <NavLink to="/reports"><MenuIcon name="description" />Reports</NavLink>
        <NavLink to="/tickets/new"><MenuIcon name="add_circle" />Report an issue</NavLink>
      </nav>
      <div className="border-t border-neutral-200 pt-4 md:mt-auto">
        <p className="break-words text-sm font-medium">{user.display_name}</p>
        <form action="/accounts/logout/" method="post">
          <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken()} />
          <button className="min-h-11 text-sm underline underline-offset-4" type="submit">Sign out</button>
        </form>
      </div>
    </aside>
    {workspace}
  </div></AccountContext.Provider>;
}
