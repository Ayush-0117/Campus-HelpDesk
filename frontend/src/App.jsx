import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes } from "react-router-dom";

import { AccountContext } from "./auth.js";
import { api, csrfToken, message } from "./api.js";
import { Editor, PublicationDetail, PublicationList } from "./Publications.jsx";
import { Dashboard } from "./Dashboard.jsx";
import { NewTicket } from "./NewTicket.jsx";
import { TicketDetail, TicketList } from "./Tickets.jsx";
import { IncidentDetail, Incidents } from "./Incidents.jsx";
import { ReviewQueue, TicketReview } from "./TicketReview.jsx";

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
        if ([401, 403].includes(failure.response?.status)) {
          const next = window.location.pathname + window.location.search;
          window.location.replace(`/accounts/login/?next=${encodeURIComponent(next)}`);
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
    return <main className="mx-auto max-w-xl px-6 py-16">
      <h1 className="text-2xl font-semibold">Campus Helpdesk</h1>
      <p className="mt-3" role={error ? "alert" : "status"}>{error || "Loading your account…"}</p>
      {error && <button className="secondary mt-4" onClick={() => window.location.reload()}>Try again</button>}
    </main>;
  }

  return <AccountContext.Provider value={user}><div className="min-h-screen md:grid md:grid-cols-[224px_minmax(0,1fr)]">
    <a className="skip-link" href="#content">Skip to content</a>
    <aside className="flex flex-col gap-5 border-b border-neutral-200 bg-neutral-50 p-5 md:min-h-screen md:border-r md:border-b-0">
      <Link to="/tickets" className="self-start text-lg font-semibold tracking-tight">Campus Helpdesk</Link>
      <nav aria-label="Main navigation" className="flex flex-wrap gap-2 md:flex-col">
        <NavLink end to="/tickets">My tickets</NavLink>
        <NavLink to="/notices">Notices</NavLink>
        <NavLink to="/reports">Reports</NavLink>
        <NavLink to="/tickets/new">Report an issue</NavLink>
        {user.capabilities.read_all_tickets && <>
          <NavLink end to="/support">Dashboard</NavLink>
          <NavLink to="/support/tickets">Support tickets</NavLink>
          <NavLink to="/support/publications">Publications</NavLink>
          <NavLink to="/support/review">Review queue</NavLink>
          <NavLink to="/support/incidents">Incidents</NavLink>
        </>}
        {user.capabilities.admin && <a href="/admin/">Administration</a>}
      </nav>
      <div className="border-t border-neutral-200 pt-4 md:mt-auto">
        <p className="break-words text-sm font-medium">{user.display_name}</p>
        <form action="/accounts/logout/" method="post">
          <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken()} />
          <button className="min-h-11 text-sm underline underline-offset-4" type="submit">Sign out</button>
        </form>
      </div>
    </aside>
    <main key={user.uuid + user.groups.join(",")} id="content" className="mx-auto w-full max-w-[1180px] px-5 py-8 md:px-10 md:py-12" tabIndex={-1}>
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
        <Route path="*" element={<><h1>Page not found</h1><Link to="/tickets">Back to tickets</Link></>} />
      </Routes>
    </main>
  </div></AccountContext.Provider>;
}
