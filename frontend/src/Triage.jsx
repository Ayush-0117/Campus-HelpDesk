import { Link } from "react-router-dom";
import { Badge } from "./Badge.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { Choice } from "./TicketReview.jsx";
import { services, severities, urgencies, priorityBands, useIncidentMutation } from "./incidentForms.js";

export function Triage({ ticket }) {
  const endpoint = `tickets/${ticket.id}/priority/`;
  const request = useApi(endpoint);
  const mutation = useIncidentMutation();
  if (!request.result) return <RequestState {...request} loading="Loading priority…" />;
  const value = request.result;
  const score = value.effective;
  function save(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    if (data.band && !data.expiry) {
      const expiry = event.currentTarget.elements.expiry;
      expiry.setCustomValidity("Choose an expiry for the override."); expiry.reportValidity(); expiry.setCustomValidity("");
      return;
    }
    const override = data.band ? { band:data.band, expires_at:new Date(data.expiry).toISOString(), reason:data.reason } : undefined;
    mutation.submit("PATCH",endpoint,{ expected_revision:value.revision, expected_modified:value.modified_at,
      severity:data.severity, urgency:data.urgency, service:data.service, reason:data.reason,
      ...(data.clear ? { override:null } : override ? { override } : {}) },request.retry);
  }
  return <section className="mt-5 rounded-xl border p-4"><h2 className="text-lg font-semibold">Support priority</h2>
    {score && <><p><Badge value={score.effective_band} /> · {score.score.toFixed(2)} / 100 · {score.version}</p>
      <p className="text-sm">Computed {score.computed_band} · {new Date(score.as_of).toLocaleString()}</p>
      <p>{Object.entries(score.components).map(([key,v])=>`${key} ${v.points.toFixed(1)}`).join(" · ")}</p>
      {[score.age_floor && `Age floor ${score.age_floor}`, score.critical_floor && `Exam floor ${score.critical_floor}`,
        score.override && `Override ${score.override.band}: ${score.override.reason}`].filter(Boolean).map(t=><p key={t}>{t}</p>)}</>}
    <p>{value.triaged ? "Reviewed triage" : "Provisional triage"}{value.pending && " · Saved score pending"}</p>
    {value.incident && <p>Priority from <Link className="underline" to={`/support/incidents/${value.incident}`}>incident {value.incident}</Link>
      {value.own && ` · Ticket priority ${value.own.effective_band}`}</p>}
    {value.service_conflict && <p role="status">Review the linked incident’s service or unlink this report.</p>}
    {ticket.status !== "Resolved" && <details className="mt-3"><summary>Review ticket priority</summary>
      <form className="mt-3 grid gap-3" onSubmit={save} key={value.modified_at}>
        <Choice label="Verified service" name="service" values={services} value={value.triage.service || value.service} />
        <Choice label="Ticket severity" name="severity" values={severities} value={value.triage.severity || "minor"} />
        <Choice label="Ticket urgency" name="urgency" values={urgencies} value={value.triage.urgency || "routine"} />
        <label>Override band<select name="band"><option value="">Keep current</option>{priorityBands.map(b=><option key={b}>{b}</option>)}</select></label>
        <label>Override expiry<input type="datetime-local" name="expiry" /></label>
        <label><input className="!size-4 !min-h-0" type="checkbox" name="clear" /> Clear override</label>
        <label>Reason<input name="reason" required maxLength={500}/></label>
        <button className="secondary" disabled={mutation.busy}>Save ticket priority</button>
      </form></details>}
    {mutation.error && <p role="alert">{mutation.error} <button onClick={request.retry}>Reload priority</button></p>}
  </section>;
}
