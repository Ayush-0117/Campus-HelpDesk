import { useEffect, useState } from "react";
import { api, message } from "./api.js";
import { useIncidentMutation } from "./incidentForms.js";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";

function Progress({ id, finished }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [checked, setChecked] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const response = await api.get(`batches/${id}/`, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setError(""); setResult(response.data); setChecked(new Date());
        if (response.data.state === "Completed") finished();
        else timer = setTimeout(poll, 2000);
      } catch (failure) { if (!controller.signal.aborted) setError(message(failure)); }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [id, refresh]); // finished reloads the incident once the persisted batch completes.
  async function reconcile() {
    try { await api.post(`batches/${id}/retry/`); setRefresh((n) => n + 1); }
    catch (failure) { setError(message(failure)); }
  }
  const tone = result?.target_status === "Resolved" ? "progress" : "info";
  const total = result ? Object.values(result.counts).reduce((sum, count) => sum + count, 0) : 0;
  return <section className="feedback mt-4" data-tone={error || result?.failures.length ? "urgent" : tone}><h2>Batch progress</h2>
    {result && total > 0 && <progress className="batch-bar" data-tone={tone}
      aria-label={result.target_status === "Resolved" ? "Bulk resolution progress" : "Background processing progress"}
      value={result.counts.Succeeded} max={total} />}
    {result && <><p role="status">{Object.entries(result.counts).map(([key, n]) => `${key} ${n}`).join(" · ")}</p>
      <p className="text-sm">Checked {checked?.toLocaleTimeString()}</p></>}
    {result?.failures.map((row) => <p key={row.ticket}>Ticket {row.ticket} · {row.failure_code}</p>)}
    {error && <p role="alert">{error}</p>}<button className="secondary" onClick={reconcile}>Reconcile batch</button>
  </section>;
}

function Preview({ incident, refresh }) {
  const action = incident.state === "Open" ? "start" : "resolve";
  const path = `incidents/${incident.id}/${action}/`;
  const preview = useApi(path);
  const mutation = useIncidentMutation();
  const data = preview.result;
  if (!data) return <RequestState {...preview} loading="Checking member status…" />;
  return <form className="mt-6 grid gap-3 rounded-xl border p-5" onSubmit={(event) => {
    event.preventDefault();
    mutation.submit("POST", path, { expected_revision: data.revision, preview_key: data.preview_key,
      resolution_note: new FormData(event.currentTarget).get("note") || "" }, refresh);
  }}>
    <h2>{action === "start" ? "Start incident work" : "Resolve incident"}</h2>
    <details><summary>{data.eligible.length} eligible · {data.blocked.length} blocked · {data.already_resolved.length} already resolved</summary>
      {["eligible", "blocked", "already_resolved"].map((key) => <p key={key}>{key.replaceAll("_", " ")} · {data[key].join(", ") || "None"}</p>)}</details>
    {action === "resolve" && <label>Shared resolution note<textarea name="note" maxLength={2000} required /></label>}
    <label><input type="checkbox" required className="!size-4 !min-h-0" /> Confirm the reviewed member list</label>
    <button className="primary" disabled={mutation.busy || data.blocked.length > 0 || !incident.tickets.length}>Confirm {action}</button>
    {mutation.error && <p role="alert">{mutation.error} <button type="button" onClick={refresh}>Reload incident</button></p>}
  </form>;
}

export function BatchWork({ incident, refresh }) {
  if (incident.active_batch) return <Progress id={incident.active_batch} finished={refresh} />;
  return incident.state === "Resolved" ? <p>Completed {incident.completed_at}</p> : <Preview incident={incident} refresh={refresh} />;
}
