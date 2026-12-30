import { useEffect, useRef, useState } from "react";
import { api, message } from "./api.js";
import { formatLocalDate } from "./dates.js";
import { useIncidentMutation } from "./incidentForms.js";
import { useApi } from "./requests.js";
import { newRequestId } from "./requestId.js";
import { RequestState } from "./RequestState.jsx";

function Progress({ incident, id, finished }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [reconnecting, setReconnecting] = useState(false);
  const [reconciling, setReconciling] = useState(false);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const [checked, setChecked] = useState(null);
  const [failureLimit, setFailureLimit] = useState(50);
  const [retryingTicket, setRetryingTicket] = useState(null);
  const [retryReason, setRetryReason] = useState("");
  const [abortOpen, setAbortOpen] = useState(false);
  const [abortReason, setAbortReason] = useState("");
  const [abortConfirm, setAbortConfirm] = useState(false);
  const mountedRef = useRef(true);
  const finishedRef = useRef(finished);
  const recovery = useIncidentMutation();

  useEffect(() => { finishedRef.current = finished; }, [finished]);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    let delay = 2000;
    async function poll() {
      try {
        const response = await api.get(`batches/${encodeURIComponent(id)}/`, {
          params: { failure_start: 0, failure_limit: failureLimit },
          signal: controller.signal,
        });
        if (controller.signal.aborted || !mountedRef.current) return;
        delay = 2000;
        setError("");
        setReconnecting(false);
        setResult(response.data);
        setChecked(new Date());
        if (response.data.state === "Completed" || response.data.state === "Aborted") {
          finishedRef.current();
        } else {
          timer = setTimeout(poll, 2000);
        }
      } catch (failure) {
        if (controller.signal.aborted || !mountedRef.current) return;
        setReconnecting(true);
        setError(message(failure));
        timer = setTimeout(poll, delay);
        delay = Math.min(delay * 2, 15000);
      }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [id, refreshTrigger, failureLimit]);

  async function reconcile() {
    if (reconciling) return;
    setReconciling(true);
    try {
      await api.post(`batches/${encodeURIComponent(id)}/retry/`, {}, {
        headers: { "Idempotency-Key": newRequestId() },
      });
      if (mountedRef.current) setRefreshTrigger((n) => n + 1);
    } catch (failure) {
      if (mountedRef.current) setError(message(failure));
    } finally {
      if (mountedRef.current) setReconciling(false);
    }
  }

  async function openRetry(ticketId) {
    setRetryingTicket({ id: ticketId, revision: null, loading: true, error: "" });
    setRetryReason("");
    try {
      const { data } = await api.get(`tickets/${encodeURIComponent(ticketId)}/`);
      if (!mountedRef.current) return;
      setRetryingTicket({ id: ticketId, revision: data.revision, status: data.status, loading: false, error: "" });
    } catch (failure) {
      if (!mountedRef.current) return;
      setRetryingTicket({ id: ticketId, revision: null, loading: false, error: message(failure) });
    }
  }

  function submitRetry(event) {
    event.preventDefault();
    const reason = retryReason.trim();
    if (!retryingTicket?.revision || !reason) return;
    const url = `incidents/${encodeURIComponent(incident.id)}/batches/${encodeURIComponent(id)}/retry-item/`;
    recovery.submit("POST", url, {
      ticket_id: retryingTicket.id, expected_revision: retryingTicket.revision, reason,
    }, () => {
      setRetryingTicket(null);
      setRetryReason("");
      setRefreshTrigger((n) => n + 1);
    });
  }

  function submitAbort(event) {
    event.preventDefault();
    const reason = abortReason.trim();
    if (!abortConfirm || !reason) return;
    const url = `incidents/${encodeURIComponent(incident.id)}/batches/${encodeURIComponent(id)}/abort/`;
    recovery.submit("POST", url, { expected_incident_revision: incident.revision, reason }, () => {
      setAbortOpen(false);
      setAbortReason("");
      setAbortConfirm(false);
      finishedRef.current();
    });
  }

  const tone = result?.target_status === "Resolved" ? "progress" : "info";
  const hasFailures = Boolean(result?.failures?.length || result?.counts?.Failed > 0);
  const total = result ? Object.values(result.counts).reduce((sum, count) => sum + count, 0) : 0;
  const emphasizeReconcile = hasFailures || reconnecting;

  return <section className="feedback mt-4" data-tone={error || hasFailures ? "urgent" : tone}>
    <h2 className="text-lg font-semibold">Batch progress</h2>
    {result && total > 0 && <progress className="batch-bar" data-tone={tone}
      aria-label={result.target_status === "Resolved" ? "Bulk resolution progress" : "Background processing progress"}
      value={result.counts.Succeeded} max={total} />}
    {result && <>
      <p role="status" aria-live="polite">{Object.entries(result.counts).map(([key, n]) => `${key} ${n}`).join(" · ")}</p>
      <p className="text-sm" aria-live="polite">
        {reconnecting ? "Reconnecting…" : `Checked ${checked ? checked.toLocaleTimeString() : "just now"}`}
      </p>
    </>}
    {hasFailures && <ul className="mt-3 divide-y divide-neutral-200 rounded-lg border border-neutral-200 bg-white px-3 text-[#171717]">
      {result.failures.map((row) => <li key={row.ticket} className="py-2.5 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>Ticket {row.ticket} · {row.failure_code} ({row.attempts} attempts)</span>
          <button type="button" className="secondary" disabled={recovery.busy} onClick={() => openRetry(row.ticket)}>Retry item</button>
        </div>
        {retryingTicket?.id === row.ticket && <form className="mt-3 grid gap-2" onSubmit={submitRetry}>
          {retryingTicket.loading && <p role="status">Checking ticket revision…</p>}
          {retryingTicket.error && <p role="alert">{retryingTicket.error}</p>}
          {retryingTicket.revision && <>
            <p className="text-sm text-neutral-600">Current status: {retryingTicket.status} (revision {retryingTicket.revision})</p>
            <label>Retry reason<input value={retryReason} onChange={(e) => setRetryReason(e.target.value)} maxLength={500} required /></label>
            <div className="flex flex-wrap gap-2">
              <button type="submit" className="primary" disabled={recovery.busy || !retryReason.trim()}>Confirm retry</button>
              <button type="button" className="secondary" onClick={() => { setRetryingTicket(null); recovery.clearError(); }}>Cancel</button>
            </div>
          </>}
        </form>}
      </li>)}
    </ul>}
    {result?.failures_truncated && <button type="button" className="secondary mt-2" onClick={() => setFailureLimit((n) => Math.min(n + 50, 100))}>
      Load more failures
    </button>}
    {error && <p role="alert" className="mt-2">{error}</p>}
    {recovery.error && <p role="alert" className="mt-2">{recovery.error}</p>}
    <div className="mt-3 flex flex-wrap gap-2">
      <button type="button" className={emphasizeReconcile ? "primary" : "secondary"} data-tone={emphasizeReconcile ? "info" : undefined}
        disabled={reconciling} onClick={reconcile}>
        {reconciling ? "Reconciling…" : "Reconcile batch"}
      </button>
      {hasFailures && !abortOpen && <button type="button" className="secondary" disabled={recovery.busy} onClick={() => setAbortOpen(true)}>
        Abort batch
      </button>}
    </div>
    {abortOpen && <form className="mt-3 grid gap-3 rounded-lg border border-neutral-200 bg-white p-4 text-[#171717]" onSubmit={submitAbort}>
      <p className="text-sm text-neutral-600">Aborting unlocks this incident while keeping already-succeeded tickets and their history intact.</p>
      <label>Abort reason<input value={abortReason} onChange={(e) => setAbortReason(e.target.value)} maxLength={500} required /></label>
      <label className="checkbox-row">
        <input type="checkbox" checked={abortConfirm} onChange={(e) => setAbortConfirm(e.target.checked)} required />
        Confirm aborting this failed batch
      </label>
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="primary" disabled={recovery.busy || !abortConfirm || !abortReason.trim()}>Confirm abort</button>
        <button type="button" className="secondary" onClick={() => { setAbortOpen(false); setAbortConfirm(false); recovery.clearError(); }}>Cancel</button>
      </div>
    </form>}
  </section>;
}

function Preview({ incident, refresh }) {
  const action = incident.state === "Open" ? "start" : "resolve";
  const path = `incidents/${encodeURIComponent(incident.id)}/${action}/`;
  const preview = useApi(path);
  const mutation = useIncidentMutation();
  const [previewOpened, setPreviewOpened] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [noteError, setNoteError] = useState("");
  const data = preview.result;
  if (!data) return <RequestState {...preview} loading="Checking member status…" />;
  return <form className="mt-6 grid gap-3 rounded-xl border border-neutral-200 p-5" onSubmit={(event) => {
    event.preventDefault();
    const rawNote = action === "resolve" ? String(new FormData(event.currentTarget).get("note") || "") : "";
    const trimmed = rawNote.trim();
    if (action === "resolve" && !trimmed) {
      setNoteError("Enter a resolution note.");
      return;
    }
    setNoteError("");
    mutation.submit("POST", path, {
      expected_revision: data.revision, preview_key: data.preview_key, resolution_note: trimmed,
    }, refresh);
  }}>
    <h2 className="text-lg font-semibold">{action === "start" ? "Start incident work" : "Resolve incident"}</h2>
    {preview.error && <RequestState {...preview} />}
    <details onToggle={(event) => { if (event.currentTarget.open) setPreviewOpened(true); }}>
      <summary className="cursor-pointer font-medium">
        {data.eligible.length} eligible · {data.blocked.length} blocked · {data.already_resolved.length} already resolved
      </summary>
      <div className="mt-2 space-y-1 text-sm">
        {["eligible", "blocked", "already_resolved"].map((key) => (
          <p key={key}>{key.replaceAll("_", " ")} · {data[key].join(", ") || "None"}</p>
        ))}
      </div>
    </details>
    {!previewOpened && <p className="text-sm text-neutral-600">Open the member summary above before confirming.</p>}
    {action === "resolve" && <label>Shared resolution note<textarea name="note" maxLength={2000} required /></label>}
    {noteError && <p role="alert" className="feedback">{noteError}</p>}
    <label className="checkbox-row">
      <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} required />
      Confirm the reviewed member list
    </label>
    <button className="primary justify-self-start" disabled={mutation.busy || !previewOpened || !confirmed || data.blocked.length > 0 || !incident.tickets.length}>
      Confirm {action}
    </button>
    {mutation.error && <p role="alert" className="feedback">{mutation.error} <button type="button" className="secondary ml-2" onClick={refresh}>Reload incident</button></p>}
  </form>;
}

export function BatchWork({ incident, refresh }) {
  if (incident.active_batch) return <Progress incident={incident} id={incident.active_batch} finished={refresh} />;
  return incident.state === "Resolved"
    ? <p className="mt-4 text-sm text-neutral-600">Completed {formatLocalDate(incident.completed_at)}</p>
    : <Preview incident={incident} refresh={refresh} />;
}
