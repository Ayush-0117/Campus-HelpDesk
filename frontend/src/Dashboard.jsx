import { Link, useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { api, message } from "./api.js";
import { SearchField } from "./SearchField.jsx";
import { Badge } from "./Badge.jsx";
import { priorityBands } from "./incidentForms.js";

const metrics = [
  ["open_tickets", "Open tickets", undefined, "/support/tickets?state=Open"],
  ["in_progress", "In progress", "info", "/support/tickets?state=In+Progress"],
  ["urgent_incidents", "Urgent incidents", "urgent", "/support/incidents?state=Active&priority=Urgent"],
  ["resolved_today", "Resolved today (IST)", "progress"],
];

export function Dashboard({ tickets = false }) {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const queue = useApi(tickets ? "support/tickets/" : "support/queue/", query);
  const summary = useApi(tickets ? null : "support/dashboard/");
  const catalog = useApi("categories/");
  const agents = useApi("support/agents/");
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const page = Number(params.get("page") || 1);
  function change(key, value, replace = false) {
    const next = new URLSearchParams(params);
    if (key !== "page") next.delete("page");
    if (value) next.set(key, value); else next.delete(key);
    setParams(next, { replace });
  }
  async function refresh() {
    setRefreshing(true); setError("");
    try { await api.post("support/refresh/"); queue.retry(); summary.retry(); }
    catch (failure) { setError(message(failure)); }
    finally { setRefreshing(false); }
  }
  const counts = summary.result;
  const options = [
    ["priority", "Priority", priorityBands], ["category", "Category", catalog.result?.map((item) => item.name) || []],
    ["state", "Status", tickets ? ["Open", "In Progress", "Resolved"] : ["Open", "In Progress", "Resolving"]],
  ];
  return <>
    <h1>{tickets ? "Support tickets" : "Support dashboard"}</h1>
    {!tickets && (!counts ? <RequestState {...summary} loading="Loading service counts…" /> : <>
      <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {metrics.map(([key, label, tone, to]) => {
          const content = <>
            <span className="block text-sm font-semibold">{label}</span>
            <strong className="text-2xl tabular-nums">{counts[key] ?? "—"}</strong>
          </>;
          return to
            ? <Link className="metric" data-tone={tone} key={key} to={to}>{content}</Link>
            : <div className="metric" data-tone={tone} key={key}>{content}</div>;
        })}
      </div>
      <p className="mt-2 text-xs text-neutral-600">Counts all tickets (including incident members). Queue groups members by incident.</p>
      <p className="mt-3 text-sm text-neutral-600"><Link className="underline" to="/support/review">Pending reviews: {counts.pending_reviews}</Link> · Awaiting match evaluation: {counts.scoring_pending} · Checked {new Date(counts.as_of).toLocaleTimeString()}</p>
      {counts.failed_batches > 0 && <p className="feedback mt-3" data-tone="urgent"><Link to="/support/incidents">Batches needing attention: {counts.failed_batches}</Link></p>}
      <h2 className="mt-6 text-xl font-semibold">Priority work queue</h2>
    </>)}
    <div className="mt-4 flex flex-wrap items-end gap-3">
      <SearchField label="Search" value={params.get("q") || ""} onSearch={(value) => change("q", value, true)} />
      {options.map(([key,label,values]) => <label key={key}>{label}
        <select value={params.get(key) || ""} onChange={(e) => change(key,e.target.value)}>
          <option value="">All</option>{values.map((v) => <option key={v}>{v}</option>)}</select></label>)}
      <label>Assignee<select value={params.get("assignee") || ""} onChange={(e) => change("assignee",e.target.value)}>
        <option value="">All agents</option>{agents.result?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
      {tickets && <><label>Incident ID<input value={params.get("incident") || ""} onChange={(e) => change("incident",e.target.value)} /></label>
        <label>Sort<select value={params.get("sort") || "newest"} onChange={(e) => change("sort",e.target.value)}>
          <option value="newest">Newest first</option><option value="priority">Priority</option></select></label></>}
      <button className="secondary" disabled={refreshing} onClick={refresh}>Refresh priority</button>
    </div>
    {error && <p className="feedback mt-3" role="alert">{error}</p>}
    {!queue.result ? <RequestState {...queue} loading="Loading work queue…" /> : <>
      {!queue.result.items.length && <p className="mt-5">No work matches these filters.</p>}
      <ul className="mt-5 divide-y rounded-xl border">
        {queue.result.items.map((row) => <li key={row.kind+row.id} className="workspace-row p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <Link state={{ back: (tickets ? "/support/tickets" : "/support") + "?" + query }}
              className="min-w-0 break-words font-semibold underline" to={row.kind === "incident" ? `/support/incidents/${row.id}` : `/tickets/${row.id}`}>{row.title}</Link>
            <div className="flex flex-wrap gap-2">
              <Badge value={row.state === "Resolved" && row.priority ? "Final priority" : (row.priority || "Priority pending")}>
                {row.priority && row.raw_score != null
                  ? `${row.state === "Resolved" ? "Final · " : ""}${row.priority} · ${row.raw_score.toFixed(1)}`
                  : undefined}
              </Badge>
              <Badge value={row.state} />
            </div>
          </div>
          <p className="mt-1 text-sm text-neutral-600">{row.kind === "incident" ? "Incident" : "Ticket"} {row.id} · {row.category}</p>
          <p className="text-sm">{row.tickets} ticket(s) · {row.reporters ?? "Unknown"} reporter(s) · {agents.result?.find((a) => a.id === row.assignee)?.name || (row.assignee ? "Previous assignee" : "Unassigned")}
            {tickets && row.requester && ` · ${row.requester}`} · Opened {new Date(row.opened).toLocaleString()}</p>
          <p className="text-sm">{row.evaluated_at ? `Evaluated ${new Date(row.evaluated_at).toLocaleString()}` : "Awaiting evaluation"}
            {row.stale && " · Refresh due"}{row.review_state && ` · ${row.review_state}`}{row.active_batch && " · Batch running"}</p>
        </li>)}
      </ul>
      <div className="mt-4 flex gap-3"><button className="secondary" disabled={page<=1} onClick={()=>change("page",page-1)}>Previous</button>
        <span>Page {page}</span><button className="secondary" disabled={!queue.result.has_more} onClick={()=>change("page",page+1)}>Next</button></div>
    </>}
  </>;
}
