import { Link, useSearchParams } from "react-router-dom";
import { useState } from "react";
import { RequestState, useApi } from "./Tickets.jsx";
import { api, message } from "./api.js";
import { priorityBands } from "./incidentForms.js";

export function Dashboard({ tickets = false }) {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const queue = useApi(tickets ? "support/tickets/" : "support/queue/", query);
  const summary = useApi("support/dashboard/");
  const catalog = useApi("categories/");
  const agents = useApi("support/agents/");
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const page = Number(params.get("page") || 1);
  function change(key, value) {
    const next = new URLSearchParams(params);
    if (key !== "page") next.delete("page");
    if (value) next.set(key, value); else next.delete(key);
    setParams(next);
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
      <dl className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {Object.entries({ open_tickets:"Open tickets", incidents:"Active incidents", pending_reviews:"Pending reviews",
          resolved_today:"Resolved today · IST" }).map(([key,label]) => <div className="rounded-xl border p-4" key={key}>
          <dt>{label}</dt><dd className="text-2xl">{counts[key]}</dd></div>)}
      </dl>
      <p className="mt-2 text-sm">Awaiting match evaluation: {counts.scoring_pending} · Checked {new Date(counts.as_of).toLocaleTimeString()}</p>
      {counts.failed_batches > 0 && <p className="feedback">Batches needing attention: {counts.failed_batches}</p>}
      <h2 className="mt-6 text-xl font-semibold">Priority work queue</h2>
    </>)}
    <div className="mt-4 flex flex-wrap items-end gap-3">
      <label>Search<input type="search" value={params.get("q") || ""} onChange={(e) => change("q",e.target.value)} /></label>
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
    {error && <p role="alert">{error}</p>}
    {!queue.result ? <RequestState {...queue} loading="Loading work queue…" /> : <>
      {!queue.result.items.length && <p className="mt-5">No work matches these filters.</p>}
      <ul className="mt-5 divide-y rounded-xl border">
        {queue.result.items.map((row) => <li key={row.kind+row.id} className="p-4">
          <Link state={{ back: (tickets ? "/support/tickets" : "/support") + "?" + query }}
            className="font-semibold underline" to={row.kind === "incident" ? `/support/incidents/${row.id}` : `/tickets/${row.id}`}>{row.title}</Link>
          <p>{row.kind} {row.id} · {row.state} · {row.priority || "Priority pending"} {row.raw_score?.toFixed(1)} · {row.category}</p>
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
