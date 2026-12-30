import { Link, useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { api, message } from "./api.js";
import { SearchField } from "./SearchField.jsx";
import { Badge } from "./Badge.jsx";
import { SupportTabs } from "./SupportTabs.jsx";
import { formatLocalDate, parsePage } from "./dates.js";
import { priorityBands } from "./incidentForms.js";

const metrics = [
  ["open_tickets", "Open tickets", undefined, "/support/tickets?state=Open"],
  ["in_progress", "In progress", "info", "/support/tickets?state=In+Progress"],
  ["urgent_incidents", "Urgent incidents", "urgent", "/support/incidents?state=Active&priority=Urgent"],
  ["resolved_today", "Resolved today (IST)", "progress"],
];

function countLabel(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`;
}

export function Dashboard({ tickets = false }) {
  const [params, setParams] = useSearchParams();
  const page = parsePage(params);
  const apiParams = new URLSearchParams(params);
  if (params.has("page")) apiParams.set("page", String(page));
  const query = apiParams.toString();
  const queue = useApi(tickets ? "support/tickets/" : "support/queue/", query);
  const summary = useApi(tickets ? null : "support/dashboard/");
  const catalog = useApi("categories/");
  const agents = useApi("support/agents/");
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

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
    ["priority", "Priority", "All priorities", priorityBands],
    ["category", "Category", "All categories", catalog.result?.map((item) => item.name) || []],
    ["state", "Status", "All statuses", tickets ? ["Open", "In Progress", "Resolved"] : ["Open", "In Progress", "Resolving"]],
  ];
  const hasFilters = Boolean(params.get("q") || params.get("priority") || params.get("category") || params.get("state") || params.get("assignee") || params.get("incident"));

  return <>
    <SupportTabs />
    <h1>{tickets ? "Support tickets" : "Support dashboard"}</h1>
    {!tickets && (!counts ? <RequestState {...summary} loading="Loading service counts…" /> : <>
      {summary.error && <RequestState {...summary} />}
      <div className="mt-5 grid grid-cols-1 gap-3 min-[341px]:grid-cols-2 lg:grid-cols-4">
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
      <p className="mt-3 flex flex-wrap gap-x-2 gap-y-1 text-sm text-neutral-600">
        <Link className="underline underline-offset-4" to="/support/review">Pending reviews: {counts.pending_reviews}</Link>
        <span aria-hidden="true">·</span>
        <Link className="underline underline-offset-4" to="/support/incidents">Incidents</Link>
        <span aria-hidden="true">·</span>
        <Link className="underline underline-offset-4" to="/support/publications">Publications</Link>
        <span aria-hidden="true">·</span>
        <span>Awaiting match evaluation: {counts.scoring_pending}</span>
        <span aria-hidden="true">·</span>
        <span aria-live="polite">Checked {new Date(counts.as_of).toLocaleTimeString()}</span>
      </p>
      {counts.failed_batches > 0 && <p className="feedback mt-3" data-tone="urgent"><Link className="underline" to="/support/incidents">Batches needing attention: {counts.failed_batches}</Link></p>}
      <h2 className="mt-6 text-xl font-semibold">Priority work queue</h2>
    </>)}
    <div className={`mt-4 grid grid-cols-1 items-end gap-3 min-[480px]:grid-cols-2 md:grid-cols-3 ${tickets ? "xl:grid-cols-4" : "xl:grid-cols-6"}`}>
      <SearchField label="Search" value={params.get("q") || ""} onSearch={(value) => change("q", value, true)} />
      {options.map(([key, label, allLabel, values]) => <label key={key}>{label}
        <select value={params.get(key) || ""} onChange={(e) => change(key, e.target.value)}>
          <option value="">{allLabel}</option>{values.map((v) => <option key={v}>{v}</option>)}</select></label>)}
      <label>Assignee<select value={params.get("assignee") || ""} onChange={(e) => change("assignee", e.target.value)}>
        <option value="">All agents</option>{agents.result?.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
      {tickets && <>
        <SearchField label="Incident ID" value={params.get("incident") || ""} onSearch={(value) => change("incident", value, true)} />
        <label>Sort<select value={params.get("sort") || "newest"} onChange={(e) => change("sort", e.target.value)}>
          <option value="newest">Newest first</option><option value="priority">Priority</option></select></label>
      </>}
      <button type="button" className="secondary justify-self-start xl:justify-self-end" disabled={refreshing} onClick={refresh}>
        {refreshing ? "Refreshing…" : "Refresh priority"}
      </button>
    </div>
    {error && <p className="feedback mt-3" role="alert">{error}</p>}
    {!queue.result ? <RequestState {...queue} loading="Loading work queue…" /> : <>
      {queue.error && <RequestState {...queue} />}
      {!queue.result.items.length ? <div className="mt-5 rounded-xl border border-neutral-200 p-6" role="status">
        <p>{hasFilters ? "No work matches these filters." : "No work items yet."}</p>
        {hasFilters && <button type="button" className="secondary mt-3" onClick={() => setParams({})}>Clear filters</button>}
      </div> : (
        <ul className="mt-5 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
          {queue.result.items.map((row) => <li key={row.kind + row.id} className="workspace-row p-4 hover:bg-neutral-50">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <Link state={{ back: (tickets ? "/support/tickets" : "/support") + (query ? `?${query}` : "") }}
                className="inline-flex min-h-[28px] min-w-0 items-center break-words py-1 font-semibold hover:underline hover:underline-offset-4"
                to={row.kind === "incident"
                  ? `/support/incidents/${encodeURIComponent(row.id)}`
                  : `/tickets/${encodeURIComponent(row.id)}`}>{row.title}</Link>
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
            <p className="text-sm">{countLabel(row.tickets, "ticket", "tickets")} · {row.reporters == null ? "Reporter count pending" : countLabel(row.reporters, "reporter", "reporters")} · {agents.result?.find((a) => a.id === row.assignee)?.name || (row.assignee ? "Previous assignee" : "Unassigned")}
              {tickets && row.requester && ` · ${row.requester}`} · Opened {formatLocalDate(row.opened)}</p>
            <p className="text-sm text-neutral-600">{row.evaluated_at ? `Evaluated ${formatLocalDate(row.evaluated_at)}` : "Awaiting evaluation"}
              {row.stale && " · Refresh due"}{row.review_state && ` · ${row.review_state}`}{row.active_batch && " · Batch running"}</p>
          </li>)}
        </ul>
      )}
      {(page > 1 || queue.result.has_more) && <nav aria-label="Queue pagination" className="mt-4 flex items-center gap-3">
        <button type="button" className="secondary" disabled={page <= 1} onClick={() => change("page", page - 1)}>Previous</button>
        <span className="text-sm">Page {page}</span>
        <button type="button" className="secondary" disabled={!queue.result.has_more} onClick={() => change("page", page + 1)}>Next</button>
      </nav>}
    </>}
  </>;
}
