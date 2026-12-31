import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "./Badge.jsx";
import { formatLocalDate, toIsoOrNull } from "./dates.js";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { Choice } from "./TicketReview.jsx";
import { services, severities, urgencies, priorityBands, useIncidentMutation } from "./incidentForms.js";

const componentLabels = { severity: "Severity", criticality: "Criticality", impact: "Reporter impact", urgency: "Urgency", age: "Age" };

export function Triage({ ticket }) {
  const endpoint = `tickets/${encodeURIComponent(ticket.id)}/priority/`;
  const request = useApi(endpoint);
  const mutation = useIncidentMutation();
  const [dateError, setDateError] = useState("");
  if (!request.result) return <RequestState {...request} loading="Loading priority…" />;
  const value = request.result;
  const score = value.effective;

  function save(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    const reason = String(data.reason || "").trim();
    if (!reason) {
      setDateError("Enter a reason for this priority change.");
      return;
    }
    let override;
    if (!data.clear && data.band) {
      const expiresAt = toIsoOrNull(data.expiry);
      if (!expiresAt) {
        setDateError("Enter a valid date and time.");
        return;
      }
      override = { band: data.band, expires_at: expiresAt, reason };
    }
    setDateError("");
    mutation.submit("PATCH", endpoint, {
      expected_revision: value.revision, expected_modified: value.modified_at,
      severity: data.severity, urgency: data.urgency, service: data.service, reason,
      ...(data.clear ? { override: null } : override ? { override } : {}),
    }, request.retry);
  }

  return <section className="mt-5 rounded-xl border border-neutral-200 p-4">
    <h2 className="text-lg font-semibold">Support priority</h2>
    {request.error && <RequestState {...request} />}
    {score && <>
      <p className="mt-2"><Badge value={score.effective_band} /> · {score.score.toFixed(1)} / 100 · {score.version}</p>
      <p className="mt-1 text-sm text-neutral-600">Computed {score.computed_band} · {formatLocalDate(score.as_of)}</p>
      <p className="mt-1 text-sm">{Object.entries(score.components).map(([key, v]) => `${componentLabels[key] || key} ${v.points.toFixed(1)}`).join(" · ")}</p>
      {[score.age_floor && `Age floor ${score.age_floor}`, score.critical_floor && `Exam floor ${score.critical_floor}`,
        score.override && `Override ${score.override.band}: ${score.override.reason} · expires ${formatLocalDate(score.override.expires_at)}`].filter(Boolean).map((t) => <p key={t} className="text-sm">{t}</p>)}
    </>}
    <p className="mt-1 text-sm">{value.triaged ? "Reviewed triage" : "Provisional triage"}{value.pending && " · Saved score pending"}</p>
    {value.incident && <p className="mt-1 text-sm">Priority from <Link className="underline" to={`/support/incidents/${encodeURIComponent(value.incident)}`}>incident {value.incident}</Link>
      {value.own && ` · Ticket priority ${value.own.effective_band}`}. Ticket triage applies when unlinked or after the incident is resolved.</p>}
    {value.service_conflict && <p role="status" className="feedback mt-2">Review the linked incident’s service or unlink this report.</p>}
    {ticket.status !== "Resolved" && <details className="mt-3"><summary className="inline-flex min-h-[44px] cursor-pointer items-center font-medium">Review ticket priority</summary>
      <form className="mt-3 grid gap-3" onSubmit={save} key={value.modified_at}>
        <Choice label="Verified service" name="service" values={services} value={value.triage.service || value.service} />
        <Choice label="Ticket severity" name="severity" values={severities} value={value.triage.severity || "minor"} />
        <Choice label="Ticket urgency" name="urgency" values={urgencies} value={value.triage.urgency || "routine"} />
        <fieldset className="grid gap-3 rounded-lg border border-neutral-200 p-3">
          <legend className="px-1 text-sm font-semibold">Priority override <span className="optional">(optional)</span></legend>
          <label>Override band<select name="band"><option value="">Keep current</option>{priorityBands.map((b) => <option key={b}>{b}</option>)}</select></label>
          <label>Override expiry<input type="datetime-local" name="expiry" /></label>
          <label className="checkbox-row"><input type="checkbox" name="clear" /> Clear override</label>
        </fieldset>
        <label>Reason<input name="reason" required maxLength={500} /></label>
        {dateError && <p role="alert" className="feedback">{dateError}</p>}
        <button className="secondary justify-self-start" disabled={mutation.busy}>Save ticket priority</button>
      </form></details>}
    {mutation.error && <p role="alert" className="feedback mt-3">{mutation.error} <button type="button" className="secondary ml-2" onClick={request.retry}>Reload priority</button></p>}
  </section>;
}
