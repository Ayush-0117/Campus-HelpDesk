import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { AccountContext } from "./auth.js";
import { adminWorkspace, api, csrfToken, message } from "./api.js";
import { ErrorBoundary } from "./ErrorBoundary.jsx";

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
  [/^\/support\/publications\/new$/, "Create draft"],
  [/^\/support\/publications/, "Publications"],
  [/^\/support$/, "Support dashboard"],
];

function NewTicketRoute() {
  const [params] = useSearchParams();
  return <NewTicket key={params.get("follow_up_of") || "new"} />;
}

function TicketReviewRoute() {
  const { id } = useParams();
  return <TicketReview key={id} />;
}

function IncidentDetailRoute() {
  const { id } = useParams();
  return <IncidentDetail key={id} />;
}

function PublicationEditorRoute() {
  const [params] = useSearchParams();
  return <Editor key={`${params.get("kind") || "Notice"}:${params.get("incident") || ""}`} />;
}

function Workspace({ user, children }) {
  const { pathname, search } = useLocation();
  const content = useRef(null);
  const previousPath = useRef(pathname);

  useEffect(() => {
    const params = new URLSearchParams(search);
    const kind = params.get("kind");
    let title;
    if (pathname === "/tickets/new" && params.get("follow_up_of")) {
      title = "Create follow-up";
    } else if (pathname.startsWith("/support/publications/new")) {
      title = "Create draft";
    } else if (pathname.startsWith("/support/publications")) {
      title = kind === "Report" ? "Publications · Reports" : kind === "Notice" ? "Publications · Notices" : "Publications";
    } else {
      title = pageTitles.find(([pattern]) => pattern.test(pathname))?.[1] || "Page not found";
    }
    document.title = `${title} | Campus Helpdesk`;
    if (pathname !== previousPath.current) content.current?.focus();
    previousPath.current = pathname;
  }, [pathname, search]);

  return <main key={user.uuid + user.groups.join(",")} ref={content}
    id={adminWorkspace ? "workspace-content" : "content"}
    className={adminWorkspace ? "admin-workspace-content" : "mx-auto w-full max-w-[1180px] px-5 py-8 md:px-10 md:py-12"}
    tabIndex={-1}>
    <ErrorBoundary key={pathname} home={adminWorkspace ? "/admin/" : "/"}>
      <Suspense fallback={<p role="status">Loading page…</p>}>{children}</Suspense>
    </ErrorBoundary>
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
      const ticketDetail = route === "/support/tickets" && pathname.startsWith("/tickets/") && pathname !== "/tickets/new";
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
  const [sessionWarning, setSessionWarning] = useState("");
  const userRef = useRef(null);
  const lastCheckedRef = useRef(0);
  const focusControllerRef = useRef(null);
  useEffect(() => { userRef.current = user; }, [user]);

  useEffect(() => {
    function readProfile({ fromFocus = false } = {}) {
      if (fromFocus && Date.now() - lastCheckedRef.current < 15_000) return;
      focusControllerRef.current?.abort();
      const controller = new AbortController();
      focusControllerRef.current = controller;
      lastCheckedRef.current = Date.now();
      api.get("me/", { signal: controller.signal }).then(({ data }) => {
        if (controller.signal.aborted) return;
        setUser(data);
        setError("");
        setSessionWarning("");
      }).catch((failure) => {
        if (controller.signal.aborted) return;
        const status = failure.response?.status;
        const code = failure.response?.data?.error?.code;
        if (!adminWorkspace && code === "admin_workspace_required") {
          setUser(null);
          window.location.replace("/admin/");
          return;
        }
        const definitiveAuth = status === 401
          || (status === 403 && (!userRef.current || ["UNAUTHENTICATED", "INACTIVE_ACCOUNT", "FORBIDDEN"].includes(code)));
        if (definitiveAuth && code !== "CSRF_FAILED") {
          setUser(null);
          const next = window.location.pathname + window.location.search;
          const loginPath = adminWorkspace ? "/admin/login/" : "/accounts/login/";
          window.location.replace(`${loginPath}?next=${encodeURIComponent(next)}`);
        } else if (userRef.current) {
          setSessionWarning("Unable to verify session right now. Keep this tab open and check your connection before submitting.");
        } else {
          setError(message(failure));
        }
      });
    }
    const onFocus = () => readProfile({ fromFocus: true });
    const onSessionCheck = () => readProfile();
    readProfile();
    window.addEventListener("focus", onFocus);
    window.addEventListener("campus-session-check", onSessionCheck);
    return () => {
      focusControllerRef.current?.abort();
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("campus-session-check", onSessionCheck);
    };
  }, []);

  if (!user) {
    return <main id={adminWorkspace ? "workspace-content" : "content"} tabIndex={-1}
      className={adminWorkspace ? "admin-workspace-content" : "mx-auto max-w-xl px-6 py-16"}>
      <h1 className={adminWorkspace ? "text-xl font-semibold" : "text-2xl font-semibold"}>
        {adminWorkspace ? "Admin workspace" : "Campus Helpdesk"}
      </h1>
      <p className="mt-3" role={error ? "alert" : "status"}>{error || "Loading your account…"}</p>
      {error && <button className="secondary mt-4" onClick={() => window.location.reload()}>Try again</button>}
    </main>;
  }

  const warningBanner = sessionWarning && (
    <div role="status" aria-live="polite" className="feedback mb-4 flex flex-wrap items-center justify-between gap-2" data-tone="attention">
      <span className="text-sm">{sessionWarning}</span>
      <button type="button" className="secondary" onClick={() => setSessionWarning("")}>Dismiss</button>
    </div>
  );

  const workspace =
    <Workspace user={user}>
      {warningBanner}
      <Routes>
        <Route path="/" element={<Navigate to={user.capabilities.read_all_tickets ? "/support" : "/tickets"} replace />} />
        <Route path="/notices" element={<PublicationList kind="Notice"/>}/>
        <Route path="/reports" element={<PublicationList kind="Report"/>}/>
        <Route path="/notices/:id" element={<PublicationDetail kind="Notice"/>}/>
        <Route path="/reports/:id" element={<PublicationDetail kind="Report"/>}/>
        <Route path="/tickets" element={<TicketList />} />
        <Route path="/tickets/new" element={<NewTicketRoute />} />
        <Route path="/tickets/:id" element={<TicketDetail />} />
        {user.capabilities.read_all_tickets && <>
          <Route path="/support" element={<Dashboard key="dashboard" />} />
          <Route path="/support/tickets" element={<Dashboard key="tickets" tickets />} />
          <Route path="/support/publications" element={<PublicationList editor/>}/>
          <Route path="/support/publications/new" element={<PublicationEditorRoute />}/>
          <Route path="/support/publications/:id" element={<PublicationDetail editor/>}/>
          <Route path="/support/review" element={<ReviewQueue />} />
          <Route path="/support/review/:id" element={<TicketReviewRoute />} />
          <Route path="/support/incidents" element={<Incidents />} />
          <Route path="/support/incidents/:id" element={<IncidentDetailRoute />} />
        </>}
        <Route path="*" element={
          <section className="max-w-lg rounded-xl border border-neutral-200 bg-white p-6">
            <h1>Page not found</h1>
            <p className="mt-2 text-sm text-neutral-600">The page you requested could not be found.</p>
            <Link className="secondary mt-4 inline-flex min-h-11 items-center" to={adminWorkspace ? "/support/tickets" : "/tickets"}>Back to tickets</Link>
          </section>
        } />
      </Routes>
    </Workspace>;

  if (adminWorkspace) {
    return <AccountContext.Provider value={user}>
      <AdminNavigation />
      {workspace}
    </AccountContext.Provider>;
  }

  return <AccountContext.Provider value={user}><div className="campus-portal min-h-screen md:grid md:grid-cols-[224px_minmax(0,1fr)]">
    <a className="skip-link" href="#content">Skip to content</a>
    <aside className="campus-sidebar flex flex-col gap-5 border-b p-5 md:min-h-screen md:border-r md:border-b-0">
      <Link to={user.capabilities.read_all_tickets ? "/support" : "/tickets"}
        aria-label={user.capabilities.read_all_tickets ? "Campus Helpdesk — Support dashboard" : "Campus Helpdesk"}
        title={user.capabilities.read_all_tickets ? "Support dashboard" : undefined}
        className="self-start text-lg font-semibold tracking-tight">Campus Helpdesk</Link>
      <nav aria-label="Main navigation" className="flex flex-wrap gap-2 md:flex-col">
        <NavLink end to="/tickets"><MenuIcon name="confirmation_number" />My tickets</NavLink>
        <NavLink to="/notices"><MenuIcon name="campaign" />Notices</NavLink>
        <NavLink to="/reports"><MenuIcon name="description" />Reports</NavLink>
        <NavLink to="/tickets/new"><MenuIcon name="add_circle" />Report an issue</NavLink>
      </nav>
      <div className="border-t border-neutral-200 pt-4 md:mt-auto">
        <p className="break-words text-sm font-medium">{user.display_name}</p>
        <form action="/accounts/logout/" method="post" onSubmit={(event) => {
          event.currentTarget.elements.csrfmiddlewaretoken.value = csrfToken();
        }}>
          <input type="hidden" name="csrfmiddlewaretoken" defaultValue={csrfToken()} />
          <button className="min-h-11 text-sm underline underline-offset-4" type="submit">Sign out</button>
        </form>
      </div>
    </aside>
    {workspace}
  </div></AccountContext.Provider>;
}
