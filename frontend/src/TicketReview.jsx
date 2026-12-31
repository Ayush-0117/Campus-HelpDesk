import { useState } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Badge } from "./Badge.jsx";
import { parsePage } from "./dates.js";
import { SupportTabs } from "./SupportTabs.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { services, severities, urgencies, useIncidentMutation } from "./incidentForms.js";

const labels = { text: "Text", category: "Category", subcategory: "Subtype", location: "Location", time: "Time" };
const suggestions = { bulk_confirmation: "Strong suggestion", review: "Review", keep_separate: "Keep separate" };

export function ReviewQueue() {
  const [params, setParams] = useSearchParams();
  const page = parsePage(params);
  const queue = useApi("support/review/", new URLSearchParams({ page }).toString());
  return <>
    <SupportTabs />
    <h1>Review queue</h1>
    <p className="mt-2 text-sm text-neutral-600">Standalone Open and In Progress tickets stay reviewable until linked to an incident or resolved.</p>
    {!queue.result ? <RequestState {...queue} loading="Loading review queue…" /> : <>
      {queue.error && <RequestState {...queue} />}
      {queue.result.items.length ? <ul className="mt-5 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
        {queue.result.items.map((item) => <li key={item.id}>
          <Link className="flex flex-col gap-2 px-4 py-3 hover:bg-neutral-50 sm:flex-row sm:items-center sm:justify-between sm:gap-3" to={`/support/review/${encodeURIComponent(item.id)}`}>
            <span className="min-w-0 break-words">
              <span className="block font-medium hover:underline hover:underline-offset-4">{item.title}</span>
              <span className="mt-1 block text-sm text-neutral-600">Ticket {item.id} · {item.category}</span>
            </span>
            <span className="shrink-0"><Badge value={item.status} /></span>
          </Link>
        </li>)}
      </ul> : <p className="mt-5 rounded-xl border border-neutral-200 p-6" role="status">No standalone reports on this page.</p>}
      {(page > 1 || queue.result.has_more) && <nav aria-label="Review pages" className="mt-4 flex items-center gap-3">
        <button type="button" className="secondary" disabled={page <= 1} onClick={() => { setParams({ page: page - 1 }); window.scrollTo?.(0, 0); }}>Previous</button>
        <span className="text-sm">Page {page}</span>
        <button type="button" className="secondary" disabled={!queue.result.has_more} onClick={() => { setParams({ page: page + 1 }); window.scrollTo?.(0, 0); }}>Next</button>
      </nav>}
    </>}
  </>;
}

export function Choice({ label, name, values, value }) {
  return <label>{label}
    <select name={name} defaultValue={value} required>
      {Object.entries(values).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
    </select>
  </label>;
}

function NewIncidentForm({ ticket, selected, removeSelected, evidence }) {
  const agents = useApi("support/agents/");
  const mutation = useIncidentMutation();
  const navigate = useNavigate();
  const [formError, setFormError] = useState("");

  function submit(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const title = String(form.get("title") || "").trim();
    const description = String(form.get("description") || "").trim();
    if (!title || !description) {
      setFormError("Enter both an incident title and investigation summary.");
      return;
    }
    setFormError("");
    mutation.submit("POST", "incidents/", {
      ...Object.fromEntries(form), title, description,
      confirmed: form.has("confirmed"), ticket_ids: [ticket.id, ...selected], expected_evidence: evidence,
    }, (result) => navigate(`/support/incidents/${encodeURIComponent(result.id)}`));
  }

  return <form className="mt-6 grid gap-3 rounded-xl border border-neutral-200 p-5" onSubmit={submit}>
    <h2 className="text-lg font-semibold">Create an incident</h2>
    <div className="text-sm">
      <p>Selected tickets: {[ticket.id, ...selected].join(", ")}</p>
      {selected.length > 0 && <ul className="mt-2 flex flex-wrap gap-2">
        {selected.map((candidateId) => <li key={candidateId}>
          <button type="button" className="secondary" onClick={() => removeSelected(candidateId)}>
            Remove {candidateId}
          </button>
        </li>)}
      </ul>}
    </div>
    <label>Incident title<input name="title" defaultValue={ticket.title} maxLength={140} required /></label>
    <label>Investigation summary<textarea name="description" defaultValue={ticket.description.slice(0, 2000)}
      maxLength={2000} rows={3} required /></label>
    <div className="grid gap-3 sm:grid-cols-3">
      <Choice label="Service" name="service" values={services} />
      <Choice label="Severity" name="severity" values={severities} />
      <Choice label="Urgency" name="urgency" values={urgencies} />
    </div>
    <label>Assign to
      <select name="assignee_uuid" required defaultValue="">
        <option value="" disabled>Choose an active agent</option>
        {agents.result?.map((agent) => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
      </select>
    </label>
    {agents.error && <RequestState {...agents} />}
    <label className="checkbox-row">
      <input type="checkbox" name="confirmed" required /> Confirm these tickets belong to this incident
    </label>
    {formError && <p role="alert" className="feedback">{formError}</p>}
    {mutation.error && <p role="alert" className="feedback">{mutation.error}</p>}
    <button className="primary justify-self-start" disabled={mutation.busy}>Create incident</button>
  </form>;
}

function ClassificationForm({ ticket, refresh }) {
  const categories = useApi("categories/");
  const mutation = useIncidentMutation();
  const [category, setCategory] = useState(ticket.category);
  const [formError, setFormError] = useState("");
  const subtypes = categories.result?.find((item) => item.name === category)?.subcategories ?? [];
  return <details className="mt-4 rounded-xl border border-neutral-200 p-4">
    <summary className="cursor-pointer font-medium">Edit classification</summary>
    <form className="mt-3 grid gap-3" onSubmit={(event) => {
      event.preventDefault();
      const raw = Object.fromEntries(new FormData(event.currentTarget));
      const reason = String(raw.reason || "").trim();
      if (!reason) {
        setFormError("Enter a reason for this reclassification.");
        return;
      }
      setFormError("");
      mutation.submit("PATCH", `tickets/${encodeURIComponent(ticket.id)}/classification/`, {
        ...raw, location: String(raw.location || "").trim(),
        other_category: String(raw.other_category || "").trim(), reason,
        expected_revision: ticket.revision, expected_modified: ticket.modified_at,
      }, refresh);
    }}>
      <label>Category<select name="category" value={category} onChange={(event) => setCategory(event.target.value)}>
        {(categories.result ?? [{ name: category }]).map((item) => <option key={item.name}>{item.name}</option>)}
      </select></label>
      {category === "Other" && <label>Other category name
        <input name="other_category" defaultValue={ticket.other_category} maxLength={100} required /></label>}
      <label>Subtype<select name="subcategory" key={`${category}:${Boolean(categories.result)}`} defaultValue={category === ticket.category ? ticket.subcategory : ""}>
        <option value="">Select a subtype</option>
        {subtypes.map((subtype) => <option key={subtype}>{subtype}</option>)}
      </select></label>
      <label>Location<input name="location" defaultValue={ticket.location} maxLength={140} /></label>
      <label>Reason<input name="reason" maxLength={500} required /></label>
      {categories.error && <RequestState {...categories} />}
      {formError && <p role="alert" className="feedback">{formError}</p>}
      {mutation.error && <p role="alert" className="feedback">{mutation.error}</p>}
      <button className="secondary justify-self-start" disabled={mutation.busy || !categories.result}>Save classification</button>
    </form>
  </details>;
}

export function TicketReview() {
  const { id } = useParams();
  const { pathname, search: locationSearch } = useLocation();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [selectedMap, setSelectedMap] = useState({});
  const [reject, setReject] = useState("");
  const [rejectError, setRejectError] = useState("");
  const ticket = useApi(`tickets/${encodeURIComponent(id)}/`);
  const matches = useApi(`tickets/${encodeURIComponent(id)}/matches/`, new URLSearchParams({ q: query }).toString());
  const decision = useIncidentMutation();
  const selection = Object.keys(selectedMap);
  const backState = { back: `${pathname}${locationSearch}` };

  if (!ticket.result) return <>
    <SupportTabs />
    <Link className="inline-flex min-h-11 items-center underline underline-offset-4" to="/support/review">Back to review queue</Link>
    <h1 className="mt-2 break-words">Duplicate review</h1>
    <RequestState {...ticket} loading="Loading ticket…" />
  </>;

  const formKey = [
    id, ticket.result.revision, ticket.result.category, ticket.result.other_category,
    ticket.result.subcategory, ticket.result.location, ticket.result.modified_at,
  ].join("|");

  return <>
    <SupportTabs />
    <Link className="inline-flex min-h-11 items-center underline underline-offset-4" to="/support/review">Back to review queue</Link>
    <h1 className="mt-2 break-words">{ticket.result.title}</h1>
    {ticket.error && <RequestState {...ticket} />}
    <p className="mt-2 text-sm text-neutral-600">Ticket {id} · {ticket.result.category}</p>
    <ClassificationForm key={formKey} ticket={ticket.result} refresh={() => { ticket.retry(); matches.retry(); }} />
    <div className="mt-6 space-y-3">
      <h2 className="text-lg font-semibold">Possible duplicates</h2>
      <p className="text-sm text-neutral-600">Provisional scores. Review each match before confirming a link.</p>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); }}>
        <label className="grow">Find a candidate<input value={search} onChange={(event) => setSearch(event.target.value)}
          maxLength={140} placeholder="Title, description, or ID" /></label>
        <button className="secondary">Search</button>
      </form>
      {!matches.result ? <RequestState {...matches} loading="Scoring candidates…" /> : <>
        {matches.error && <RequestState {...matches} />}
        {matches.result.scoring_pending && <div className="feedback" role="status">
          <p>Scoring is temporarily unavailable. You can still search for reports and review them manually.</p>
          <button type="button" className="secondary mt-2" onClick={matches.retry}>Retry scoring</button>
        </div>}
        {matches.result.truncated && <p className="feedback">The candidate snapshot was capped. Scores cover the loaded candidates.</p>}
        {matches.result.items.length === 0 && <p>No matching candidates in this snapshot.</p>}
        {matches.result.items.map((item) => {
          const key = `${item.kind}/${item.id}`;
          const badgeTone = ["bulk_confirmation", "review"].includes(item.band) ? "attention" : "neutral";
          return <article key={key} className="rounded-xl border border-neutral-200 p-4">
            <header className="flex flex-wrap items-start justify-between gap-2">
              <Link className="min-w-0 break-words font-semibold hover:underline hover:underline-offset-4"
                state={item.kind === "incident" ? { ...backState, ticketId: id, evidence: matches.result.source_evidence } : backState}
                to={item.kind === "incident"
                  ? `/support/incidents/${encodeURIComponent(item.id)}`
                  : `/tickets/${encodeURIComponent(item.id)}`}>{item.title}</Link>
              <Badge value={item.band || "Priority pending"} tone={badgeTone}>
                {item.score === null ? "Awaiting score" : `${item.score.toFixed(1)} / 100 · ${suggestions[item.band]}`}
              </Badge>
            </header>
            <p className="mt-2 text-sm text-neutral-600">{item.category} · {item.kind} {item.id}</p>
            <p className="mt-2 break-words">{item.description}</p>
            {item.requires_individual_review && <p className="mt-2 text-sm font-medium">Review this candidate individually.</p>}
            {item.score !== null && <details className="mt-3"><summary className="cursor-pointer font-medium">Score breakdown</summary>
              <dl className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-5">
                {Object.entries(item.components).map(([name, value]) => <div key={name}>
                  <dt>{labels[name]}</dt><dd>{value.points === null ? "Unavailable" : `${value.points.toFixed(1)} pts`}</dd>
                </div>)}
              </dl>
            </details>}
            {item.kind === "ticket" && selectedMap[item.id] && JSON.stringify(selectedMap[item.id]) !== JSON.stringify(item.evidence) && (
              <p role="status" className="feedback mt-2">This candidate changed since you selected it. Remove and re-select it before creating an incident.</p>
            )}
            <div className="mt-3 flex flex-wrap items-center gap-3">
              {item.kind === "ticket" ? <label className="checkbox-row">
                <input type="checkbox" checked={Boolean(selectedMap[item.id])}
                  onChange={(event) => {
                    const checked = event.target.checked;
                    setSelectedMap((current) => {
                      if (checked) return { ...current, [item.id]: item.evidence };
                      const next = { ...current };
                      delete next[item.id];
                      return next;
                    });
                  }} /> Include in new incident
              </label> : <span className="text-sm text-neutral-600">Existing incident — open it to link this ticket.</span>}
              <button type="button" className="secondary" onClick={() => {
                decision.clearError();
                setReject(reject === key ? "" : key);
                setRejectError("");
              }}>Reject suggestion</button>
            </div>
            {reject === key && <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(event) => {
              event.preventDefault();
              const reason = String(new FormData(event.currentTarget).get("reason") || "").trim();
              if (!reason) {
                setRejectError("Enter a rejection reason.");
                return;
              }
              setRejectError("");
              decision.submit("POST", `tickets/${encodeURIComponent(id)}/matches/`, {
                candidate_kind: item.kind, candidate_id: item.id, reason,
                expected_evidence: { source: matches.result.source_evidence, candidate: item.evidence },
              }, () => {
                setReject("");
                if (item.kind === "ticket") {
                  setSelectedMap((current) => {
                    const next = { ...current };
                    delete next[item.id];
                    return next;
                  });
                }
                matches.retry();
              });
            }}>
              <label className="grow">Rejection reason<input name="reason" maxLength={500} required /></label>
              <button className="secondary" disabled={decision.busy}>Confirm rejection</button>
              {rejectError && <p role="alert" className="feedback w-full">{rejectError}</p>}
              {decision.error && <p role="alert" className="feedback w-full">{decision.error}</p>}
            </form>}
          </article>;
        })}
      </>}
    </div>
    {matches.result && (() => {
      const hiddenSelection = selection.filter(
        (ticketId) => !matches.result.items.some((item) => item.kind === "ticket" && item.id === ticketId),
      );
      return hiddenSelection.length > 0 && (
        <p role="status" className="feedback mt-4">
          Selected {hiddenSelection.length === 1 ? "ticket is" : "tickets are"} outside the current search results ({hiddenSelection.join(", ")}). Review carefully or remove before creating an incident.
        </p>
      );
    })()}
    {matches.result && <NewIncidentForm
      ticket={ticket.result}
      selected={selection}
      removeSelected={(candidateId) => setSelectedMap((current) => {
        const next = { ...current };
        delete next[candidateId];
        return next;
      })}
      evidence={{ [ticket.result.id]: matches.result.source_evidence, ...selectedMap }}
    />}
  </>;
}
