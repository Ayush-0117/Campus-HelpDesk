import { useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";

import { BatchWork } from "./BatchWork.jsx";
import { Badge } from "./Badge.jsx";
import { formatLocalDate, toIsoOrNull } from "./dates.js";
import { SupportTabs } from "./SupportTabs.jsx";
import { Choice } from "./TicketReview.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { priorityBands, services, severities, urgencies, useIncidentMutation } from "./incidentForms.js";

const priorityLabels = { severity: "Severity", criticality: "Criticality", impact: "Reporter impact", urgency: "Urgency", age: "Age" };

export function Incidents() {
  const [filters, setFilters] = useSearchParams();
  const query = filters.toString();
  const agents = useApi("support/agents/");
  function filter(key, value) {
    const next = new URLSearchParams(filters);
    if (value) next.set(key, value); else next.delete(key);
    setFilters(next);
  }
  const incidents = useApi("incidents/", query);
  const hasFilters = Boolean(filters.get("state") || filters.get("owner") || filters.get("priority"));
  return <>
    <SupportTabs />
    <h1>Incidents</h1>
    <div className="mt-4 grid grid-cols-1 items-end gap-3 min-[480px]:grid-cols-3 max-w-2xl">
      <label>State<select value={filters.get("state") || ""} onChange={(event) => filter("state", event.target.value)}>
        <option value="">All states</option>{["Active", "Open", "In Progress", "Resolving", "Resolved"].map((state) => <option key={state}>{state}</option>)}</select></label>
      <label>Owner<select value={filters.get("owner") || ""} onChange={(event) => filter("owner", event.target.value)}>
        <option value="">All agents</option>{agents.result?.map((agent) => <option key={agent.id} value={agent.id}>{agent.name}</option>)}</select></label>
      <label>Priority<select value={filters.get("priority") || ""} onChange={(event) => filter("priority", event.target.value)}>
        <option value="">All priorities</option>
        {priorityBands.map((value) => <option key={value}>{value}</option>)}
      </select></label>
    </div>
    {!incidents.result ? <RequestState {...incidents} loading="Loading incidents…" /> : <>
      {incidents.error && <RequestState {...incidents} />}
      {incidents.result.truncated && <p className="feedback mt-4">The incident snapshot was capped.</p>}
      {incidents.result.items.length ? <ul className="mt-5 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
        {incidents.result.items.map((item) => <li key={item.id}>
          <Link className="flex flex-wrap items-start justify-between gap-3 px-4 py-3 hover:bg-neutral-50"
            to={`/support/incidents/${encodeURIComponent(item.id)}`}>
            <span><strong className="block hover:underline hover:underline-offset-4">{item.title}</strong>
              <span className="mt-1 flex flex-wrap items-center gap-2 text-sm text-neutral-600">
                <Badge value={item.state} /> {item.priority.reporter_count} {item.priority.reporter_count === 1 ? "reporter" : "reporters"}
              </span>
            </span>
            <Badge value={item.priority.effective_band}>{item.priority.effective_band} · {item.priority.score.toFixed(1)}</Badge>
          </Link>
        </li>)}
      </ul> : <div className="mt-5 rounded-xl border border-neutral-200 p-6" role="status">
        <p>{hasFilters ? "No incidents match these filters." : "No incidents yet."}</p>
        {hasFilters && <button type="button" className="secondary mt-3" onClick={() => setFilters({})}>Clear filters</button>}
      </div>}
    </>}
  </>;
}

function Priority({ incident, refresh }) {
  const priority = incident.priority;
  const mutation = useIncidentMutation();
  const [dateError, setDateError] = useState("");
  const endpoint = `incidents/${encodeURIComponent(incident.id)}/`;
  const canEdit = ["Open", "In Progress"].includes(incident.state);

  function override(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const reason = String(values.reason || "").trim();
    const expiresAt = toIsoOrNull(values.expires_at);
    if (!reason) {
      setDateError("Enter a reason for this override.");
      return;
    }
    if (!expiresAt) {
      setDateError("Enter a valid date and time.");
      return;
    }
    setDateError("");
    mutation.submit("PATCH", endpoint, {
      expected_revision: incident.revision,
      override: { band: values.band, reason, expires_at: expiresAt },
    }, refresh);
  }

  return <section className="mt-6 rounded-xl border border-neutral-200 p-5">
    <h2 className="text-lg font-semibold">Priority breakdown</h2>
    <p className="mt-2"><Badge value={priority.effective_band} /> · {priority.score.toFixed(1)} / 100 · {priority.reporter_count} distinct reporters</p>
    <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
      {Object.entries(priority.components).map(([name, item]) => <div key={name}>
        <dt>{priorityLabels[name]}</dt><dd>{item.points.toFixed(1)} pts</dd>
      </div>)}
    </dl>
    <p className="mt-3 text-sm">Computed band: {priority.computed_band}</p>
    {priority.age_floor && <p className="text-sm">Age floor: {priority.age_floor}</p>}
    {priority.critical_floor && <p className="text-sm">Live exam floor: {priority.critical_floor}</p>}
    {priority.override && <p className="text-sm">Override: {priority.override.band} · {priority.override.reason} · expires {formatLocalDate(priority.override.expires_at)}</p>}
    {canEdit && <>
      <button type="button" className="secondary mt-3" disabled={mutation.busy}
        onClick={() => mutation.submit("PATCH", endpoint, { expected_revision: incident.revision }, refresh)}>Refresh saved priority</button>
      <details className="mt-3">
        <summary className="cursor-pointer font-medium">Override priority</summary>
        <form className="mt-3 grid gap-3" onSubmit={override}>
          <Choice label="Priority band" name="band" values={Object.fromEntries(priorityBands.map((band) => [band, band]))} />
          <label>Reason<input name="reason" maxLength={500} required /></label>
          <label>Expires at<input name="expires_at" type="datetime-local" required /></label>
          {dateError && <p role="alert" className="feedback">{dateError}</p>}
          <div className="flex flex-wrap gap-3">
            <button className="secondary" disabled={mutation.busy}>Save override</button>
            {priority.override && <button type="button" className="secondary" disabled={mutation.busy}
              onClick={() => mutation.submit("PATCH", endpoint, { expected_revision: incident.revision, override: null }, refresh)}>
              Clear override
            </button>}
          </div>
        </form>
      </details>
    </>}
    {mutation.error && <p role="alert" className="feedback mt-3">{mutation.error}</p>}
  </section>;
}

function Ownership({ incident, refresh }) {
  const agents = useApi("support/agents/");
  const mutation = useIncidentMutation();
  if (!agents.result) return <RequestState {...agents} loading="Loading active agents…" />;
  const activeOwner = agents.result.find((agent) => agent.id === incident.assignee_uuid);
  return <form className="mt-6 rounded-xl border border-neutral-200 p-5" onSubmit={(event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    mutation.submit("PATCH", `incidents/${encodeURIComponent(incident.id)}/`, {
      ...values, reason: String(values.reason || "").trim(), expected_revision: incident.revision,
    }, refresh);
  }}>
    <h2 className="text-lg font-semibold">Assignment and impact</h2>
    <fieldset className="mt-3 grid gap-3 sm:grid-cols-2" disabled={!["Open", "In Progress"].includes(incident.state)}>
      <legend className="sr-only">Assignment and impact fields</legend>
      <label>Assigned agent<select name="assignee_uuid" defaultValue={activeOwner?.id ?? ""} required>
        <option value="" disabled>Choose an active agent</option>
        {agents.result.map((agent) => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
      </select></label>
      <label>Reassignment reason<input name="reason" maxLength={500} /></label>
      <Choice label="Service" name="service" values={services} value={incident.service} />
      <Choice label="Severity" name="severity" values={severities} value={incident.severity} />
      <Choice label="Urgency" name="urgency" values={urgencies} value={incident.urgency} />
      <button className="secondary justify-self-start self-end" disabled={mutation.busy}>Save assignment and impact</button>
    </fieldset>
    {mutation.error && <p role="alert" className="feedback mt-3">{mutation.error}</p>}
  </form>;
}

function Membership({ incident, selected, evidence, refresh }) {
  const mutation = useIncidentMutation();
  const [unlink, setUnlink] = useState("");
  const [formError, setFormError] = useState("");
  const canLink = ["Open", "In Progress"].includes(incident.state);

  function submit(event, action) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const ticketId = action === "link" ? String(values.get("ticket_id") || "").trim() : unlink;
    const reason = String(values.get("reason") || "").trim();
    if (!ticketId) {
      setFormError("Enter a ticket ID.");
      return;
    }
    if (action === "unlink" && !reason) {
      setFormError("Enter a reason to unlink this ticket.");
      return;
    }
    setFormError("");
    mutation.submit("POST", `incidents/${encodeURIComponent(incident.id)}/members/`, {
      action, ticket_ids: [ticketId],
      ...(action === "link" && evidence && ticketId === selected ? { expected_evidence: { [selected]: evidence } } : {}),
      reason, confirmed: values.has("confirmed"), expected_revision: incident.revision,
    }, () => { setUnlink(""); refresh(); });
  }

  return <section className="mt-6 rounded-xl border border-neutral-200 p-5">
    <h2 className="text-lg font-semibold">Linked tickets</h2>
    {incident.tickets.length ? <ul className="mt-3 divide-y divide-neutral-200">
      {incident.tickets.map((ticket) => <li key={ticket.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
        <Link className="break-words hover:underline hover:underline-offset-4" to={`/tickets/${encodeURIComponent(ticket.id)}`}>{ticket.title}</Link>
        <div className="flex items-center gap-3">
          <Badge value={ticket.status} />
          {canLink && <button type="button" className="secondary" aria-label={`Unlink ticket ${ticket.id}`}
            onClick={() => setUnlink(unlink === ticket.id ? "" : ticket.id)}>Unlink</button>}
        </div>
      </li>)}
    </ul> : <p className="mt-2">No linked tickets.</p>}
    {unlink && <form className="mt-3 grid gap-3" onSubmit={(event) => submit(event, "unlink")}>
      <label>Reason to unlink ticket {unlink}<input name="reason" maxLength={500} required /></label>
      <label className="checkbox-row"><input name="confirmed" type="checkbox" required /> Confirm unlink</label>
      <button className="secondary justify-self-start" disabled={mutation.busy}>Unlink ticket</button>
    </form>}
    {canLink && <form className="mt-4 grid gap-3 border-t border-neutral-200 pt-4" onSubmit={(event) => submit(event, "link")}>
      <label>Ticket ID<input name="ticket_id" defaultValue={selected} maxLength={140} required /></label>
      <label className="checkbox-row"><input name="confirmed" type="checkbox" required /> Confirm this ticket belongs to the incident</label>
      <button className="secondary justify-self-start" disabled={mutation.busy}>Link ticket</button>
    </form>}
    {formError && <p role="alert" className="feedback mt-3">{formError}</p>}
    {mutation.error && <p role="alert" className="feedback mt-3">{mutation.error}</p>}
  </section>;
}

export function IncidentDetail() {
  const { id } = useParams();
  const { state } = useLocation();
  const request = useApi(`incidents/${encodeURIComponent(id)}/`);
  if (!request.result) return <>
    <SupportTabs />
    <Link className="inline-flex min-h-11 items-center underline underline-offset-4" to="/support/incidents">Back to incidents</Link>
    <h1 className="mt-2 break-words">Incident details</h1>
    <RequestState {...request} loading="Loading incident…" />
  </>;
  const incident = request.result;
  return <>
    <SupportTabs />
    <Link className="inline-flex min-h-11 items-center underline underline-offset-4" to="/support/incidents">Back to incidents</Link>
    <h1 className="mt-2 break-words">{incident.title}</h1>
    {request.error && <RequestState {...request} />}
    <p className="mt-2 text-sm text-neutral-600"><Badge value={incident.state} /> · {incident.category}</p>
    <p className="mt-3 whitespace-pre-wrap break-words">{incident.description}</p>
    <Priority key={`priority-${incident.revision}`} incident={incident} refresh={request.retry} />
    <div className="mt-4 flex flex-wrap gap-3">
      <Link className="secondary" to={`/support/publications/new?kind=Notice&incident=${encodeURIComponent(incident.id)}`}>Draft notice</Link>
      {incident.state === "Resolved" && <Link className="secondary" to={`/support/publications/new?kind=Report&incident=${encodeURIComponent(incident.id)}`}>Draft report</Link>}
    </div>
    <BatchWork incident={incident} refresh={request.retry} />
    <Ownership key={`owner-${incident.revision}`} incident={incident} refresh={request.retry} />
    <Membership key={`members-${incident.revision}`} incident={incident} selected={state?.ticketId} evidence={state?.evidence} refresh={request.retry} />
  </>;
}
