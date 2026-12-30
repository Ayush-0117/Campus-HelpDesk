import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Badge } from "./Badge.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { services, severities, urgencies, useIncidentMutation } from "./incidentForms.js";

const labels = { text: "Text", category: "Category", subcategory: "Subtype", location: "Location", time: "Time" };
const suggestions = { bulk_confirmation: "Strong suggestion", review: "Review", keep_separate: "Keep separate" };

export function ReviewQueue() {
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page") || 1);
  const queue = useApi("support/review/", new URLSearchParams({ page }).toString());
  if (!queue.result) return <><h1>Review queue</h1><RequestState {...queue} loading="Loading review queue…" /></>;
  return <>
    <h1>Review queue</h1>
    {queue.result.items.length ? <ul className="mt-5 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
      {queue.result.items.map((item) => <li key={item.id}>
        <Link className="block px-4 py-3 hover:bg-neutral-50" to={`/support/review/${item.id}`}>
          <span className="block font-medium">{item.title}</span>
          <span className="mt-1 flex flex-wrap items-center gap-2 text-sm text-neutral-600">{item.category} <Badge value={item.status} /></span>
        </Link>
      </li>)}
    </ul> : <p className="mt-5">No standalone reports on this page.</p>}
    {(page > 1 || queue.result.has_more) && <nav aria-label="Review pages" className="mt-4 flex items-center gap-3">
      <button type="button" className="secondary" disabled={page <= 1} onClick={() => setParams({ page: page - 1 })}>Previous</button>
      <span>Page {page}</span>
      <button type="button" className="secondary" disabled={!queue.result.has_more} onClick={() => setParams({ page: page + 1 })}>Next</button>
    </nav>}
  </>;
}

export function Choice({ label, name, values, value }) {
  return <label>{label}
    <select name={name} defaultValue={value} required>
      {Object.entries(values).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
    </select>
  </label>;
}

function NewIncidentForm({ ticket, selected, evidence }) {
  const agents = useApi("support/agents/");
  const mutation = useIncidentMutation();
  const navigate = useNavigate();
  function submit(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    mutation.submit("POST", "incidents/", {
      ...Object.fromEntries(form), confirmed: form.has("confirmed"), ticket_ids: [ticket.id, ...selected], expected_evidence:evidence,
    }, (result) => navigate(`/support/incidents/${result.id}`));
  }
  return <form className="mt-6 grid gap-3 rounded-xl border border-neutral-200 p-5" onSubmit={submit}>
    <h2 className="text-lg font-semibold">Create an incident</h2>
    <p className="text-sm">Selected tickets: {[ticket.id, ...selected].join(", ")}</p>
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
    <label className="flex items-center gap-2">
      <input type="checkbox" name="confirmed" required className="!mt-0 !size-4 !min-h-0" /> Confirm these tickets belong to this incident
    </label>
    {mutation.error && <p role="alert" className="feedback">{mutation.error}</p>}
    <button className="primary justify-self-start" disabled={mutation.busy}>Create incident</button>
  </form>;
}

function ClassificationForm({ ticket, refresh }) {
  const categories = useApi("categories/");
  const mutation = useIncidentMutation();
  const [category, setCategory] = useState(ticket.category);
  const subtypes = categories.result?.find((item) => item.name === category)?.subcategories ?? [];
  return <details className="mt-4 rounded-xl border border-neutral-200 p-4">
    <summary className="cursor-pointer font-medium">Edit classification</summary>
    <form className="mt-3 grid gap-3" onSubmit={(event) => {
      event.preventDefault();
      mutation.submit("PATCH", `tickets/${ticket.id}/classification/`, {
        ...Object.fromEntries(new FormData(event.currentTarget)), expected_revision: ticket.revision,
        expected_modified: ticket.modified_at,
      }, refresh);
    }}>
      <label>Category<select name="category" value={category} onChange={(event) => setCategory(event.target.value)}>
        {(categories.result ?? [{ name: category }]).map((item) => <option key={item.name}>{item.name}</option>)}
      </select></label>
      {category === "Other" && <label>Other category name
        <input name="other_category" defaultValue={ticket.other_category} maxLength={100} required /></label>}
      <label>Subtype<select name="subcategory" key={category} defaultValue={category === ticket.category ? ticket.subcategory : ""}>
        <option value="">Select a subtype</option>
        {subtypes.map((subtype) => <option key={subtype}>{subtype}</option>)}
      </select></label>
      <label>Location<input name="location" defaultValue={ticket.location} maxLength={140} /></label>
      <label>Reason<input name="reason" maxLength={500} required /></label>
      {mutation.error && <p role="alert" className="feedback">{mutation.error}</p>}
      <button className="secondary justify-self-start" disabled={mutation.busy || !categories.result}>Save classification</button>
    </form>
  </details>;
}

export function TicketReview() {
  const { id } = useParams();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [selection, setSelection] = useState([]);
  const [snapshots,setSnapshots] = useState({});
  const [reject, setReject] = useState("");
  const ticket = useApi(`tickets/${id}/`);
  const matches = useApi(`tickets/${id}/matches/`, new URLSearchParams({ q: query }).toString());
  const decision = useIncidentMutation();
  if (!ticket.result) return <RequestState {...ticket} />;
  return <>
    <Link className="underline underline-offset-4" to="/support/review">Back to review queue</Link>
    <h1 className="mt-4 break-words">{ticket.result.title}</h1>
    <p className="mt-2 text-sm text-neutral-600">Ticket {id} · {ticket.result.category}</p>
    <ClassificationForm key={id + ticket.result.category + ticket.result.subcategory + ticket.result.location}
      ticket={ticket.result} refresh={() => { ticket.retry(); matches.retry(); }} />
    <div className="mt-6 space-y-3">
      <h2 className="text-lg font-semibold">Possible duplicates</h2>
      <p className="text-sm text-neutral-600">Provisional scores. Review each match before confirming a link.</p>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); }}>
        <label className="grow">Find a candidate<input value={search} onChange={(event) => setSearch(event.target.value)}
          maxLength={140} placeholder="Title, description, or ID" /></label>
        <button className="secondary">Search</button>
      </form>
      {!matches.result ? <RequestState {...matches} loading="Scoring candidates…" /> : <>
        {matches.result.scoring_pending && <div className="feedback" role="status">
          <p>Scoring is temporarily unavailable. You can still search for reports and review them manually.</p>
          <button type="button" className="secondary mt-2" onClick={matches.retry}>Retry scoring</button>
        </div>}
        {matches.result.truncated && <p className="feedback">The candidate snapshot was capped. Scores cover the loaded candidates.</p>}
        {matches.result.items.length === 0 && <p>No matching candidates in this snapshot.</p>}
        {matches.result.items.map((item) => {
          const key = `${item.kind}/${item.id}`;
          return <article key={key} className="rounded-xl border border-neutral-200 p-4">
            <header className="flex flex-wrap items-start justify-between gap-2">
              <Link className="font-semibold underline underline-offset-4"
                state={item.kind === "incident" ? { ticketId: id, evidence:matches.result.source_evidence } : undefined}
                to={item.kind === "incident" ? `/support/incidents/${item.id}` : `/tickets/${item.id}`}>{item.title}</Link>
              <span className="status" data-tone={["bulk_confirmation", "review"].includes(item.band) ? "attention" : undefined}>{item.score === null ? "Awaiting score"
                : `${item.score.toFixed(1)} / 100 · ${suggestions[item.band]}`}</span>
            </header>
            <p className="mt-2 text-sm text-neutral-600">{item.category} · {item.kind} {item.id}</p>
            <p className="mt-2 break-words">{item.description}</p>
            {item.requires_individual_review && <p className="mt-2 text-sm font-medium">Review this candidate individually.</p>}
            {item.score !== null && <details className="mt-3"><summary className="cursor-pointer">Score breakdown</summary>
              <dl className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-5">
                {Object.entries(item.components).map(([name, value]) => <div key={name}>
                  <dt>{labels[name]}</dt><dd>{value.points === null ? "Unavailable" : `${value.points.toFixed(1)} pts`}</dd>
                </div>)}
              </dl>
            </details>}
            <div className="mt-3 flex flex-wrap items-center gap-3">
              {item.kind === "ticket" && <label className="flex items-center gap-2">
                <input type="checkbox" className="!mt-0 !size-4 !min-h-0" checked={selection.includes(item.id)}
                  onChange={(event) => {setSnapshots((current)=>({...current,[item.id]:item.evidence})); setSelection((current) => event.target.checked
                    ? [...current, item.id] : current.filter((value) => value !== item.id));}} /> Include in new incident
              </label>}
              <button type="button" className="secondary" onClick={() => setReject(reject === key ? "" : key)}>Reject suggestion</button>
            </div>
            {reject === key && <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(event) => {
              event.preventDefault();
              const reason = new FormData(event.currentTarget).get("reason");
              decision.submit("POST", `tickets/${id}/matches/`, {
                candidate_kind: item.kind, candidate_id: item.id, reason,
                expected_evidence:{source:matches.result.source_evidence,candidate:item.evidence},
              }, () => { setReject(""); setSelection((current) => current.filter((value) => value !== item.id)); matches.retry(); });
            }}>
              <label className="grow">Rejection reason<input name="reason" maxLength={500} required /></label>
              <button className="secondary" disabled={decision.busy}>Confirm rejection</button>
              {decision.error && <p role="alert" className="feedback w-full">{decision.error}</p>}
            </form>}
          </article>;
        })}
      </>}
    </div>
    {matches.result && <NewIncidentForm ticket={ticket.result} selected={selection}
      evidence={{[ticket.result.id]:matches.result.source_evidence,...Object.fromEntries(selection.map(id=>[id,snapshots[id]]))}} />}
  </>;
}
