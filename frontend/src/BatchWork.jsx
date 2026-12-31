import { useEffect, useRef, useState } from "react";
import { api, message } from "./api.js";
import { formatLocalDate } from "./dates.js";
import { useIncidentMutation } from "./incidentForms.js";
import { useApi } from "./requests.js";
import { newRequestId } from "./requestId.js";
import { RequestState } from "./RequestState.jsx";

const failurePageSize = 50;

function Progress({ incident, id, finished }) {
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState("");
  const [reconnecting, setReconnecting] = useState(false);
  const [reconciling, setReconciling] = useState(false);
  const [accessEnded, setAccessEnded] = useState(false);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const [checked, setChecked] = useState(null);
  const [failurePage, setFailurePage] = useState(0);
  const [retryingTicket, setRetryingTicket] = useState(null);
  const [retryReason, setRetryReason] = useState("");
  const [abortOpen, setAbortOpen] = useState(false);
  const [abortReason, setAbortReason] = useState("");
  const [abortConfirm, setAbortConfirm] = useState(false);
  const mountedRef = useRef(true);
  const finishedRef = useRef(finished);
  const retryRequestRef = useRef(null);
  const recovery = useIncidentMutation();
  const result = snapshot?.data;
  const rows = snapshot?.page === failurePage && Array.isArray(result.failures) ? result.failures : null;
  const active = !accessEnded && (!result || result.state === "Active");

  useEffect(() => { finishedRef.current = finished; }, [finished]);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      retryRequestRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    let delay = 2000;
    async function poll() {
      try {
        const { data } = await api.get(`batches/${encodeURIComponent(id)}/`, {
          params: { failure_start: failurePage * failurePageSize, failure_limit: failurePageSize },
          signal: controller.signal,
        });
        if (controller.signal.aborted || !mountedRef.current) return;
        delay = 2000;
        setError("");
        setReconnecting(false);
        setSnapshot({ page: failurePage, data });
        setChecked(new Date());
        if (data.state === "Completed" || data.state === "Aborted") {
          retryRequestRef.current?.abort();
          setRetryingTicket(null);
          finishedRef.current();
          return;
        }
        const lastPage = Math.max(0, Math.ceil(data.counts.Failed / failurePageSize) - 1);
        if (failurePage > lastPage) {
          retryRequestRef.current?.abort();
          setRetryingTicket(null);
          setFailurePage((current) => current === failurePage ? lastPage : current);
          return;
        }
        const pageFailures = Array.isArray(data.failures) ? data.failures : [];
        setRetryingTicket((current) => current && pageFailures.some((row) => row.ticket === current.id) ? current : null);
        timer = setTimeout(poll, 2000);
      } catch (failure) {
        if (controller.signal.aborted || !mountedRef.current) return;
        const status = failure.response?.status;
        if (status === 401 || status === 403 || status === 404) {
          retryRequestRef.current?.abort();
          setRetryingTicket(null);
          setSnapshot(null);
          setAccessEnded(true);
          setReconnecting(false);
          setError(
            status === 404
              ? "This batch could not be found."
              : "Access to this batch is no longer available. Sign in again or refresh.",
          );
          return;
        }
        setReconnecting(true);
        setError(message(failure));
        timer = setTimeout(poll, delay);
        delay = Math.min(delay * 2, 15000);
      }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [id, refreshTrigger, failurePage]);

  function clearRetry() {
    retryRequestRef.current?.abort();
    setRetryingTicket(null);
    setRetryReason("");
  }

  function changeFailurePage(page) {
    clearRetry();
    recovery.clearError();
    setFailurePage(page);
  }

  async function reconcile() {
    if (reconciling || !active) return;
    recovery.clearError();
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
    retryRequestRef.current?.abort();
    const controller = new AbortController();
    retryRequestRef.current = controller;
    recovery.clearError();
    setAbortOpen(false);
    setAbortConfirm(false);
    setAbortReason("");
    setRetryingTicket({ id: ticketId, revision: null, loading: true, error: "" });
    setRetryReason("");
    try {
      const { data } = await api.get(`tickets/${encodeURIComponent(ticketId)}/`, { signal: controller.signal });
      if (!mountedRef.current || controller.signal.aborted) return;
      setRetryingTicket((current) => current?.id === ticketId
        ? { id: ticketId, revision: data.revision, status: data.status, loading: false, error: "" } : current);
    } catch (failure) {
      if (!mountedRef.current || controller.signal.aborted) return;
      setRetryingTicket((current) => current?.id === ticketId
        ? { id: ticketId, revision: null, loading: false, error: message(failure) } : current);
    }
  }

  function submitRetry(event) {
    event.preventDefault();
    const reason = retryReason.trim();
    if (!active || !retryingTicket?.revision || !reason || !rows?.some((row) => row.ticket === retryingTicket.id)) return;
    const url = `incidents/${encodeURIComponent(incident.id)}/batches/${encodeURIComponent(id)}/retry-item/`;
    recovery.submit("POST", url, {
      ticket_id: retryingTicket.id, expected_revision: retryingTicket.revision, reason,
    }, () => {
      clearRetry();
      setRefreshTrigger((n) => n + 1);
    });
  }

  function submitAbort(event) {
    event.preventDefault();
    const reason = abortReason.trim();
    if (!active || !abortConfirm || !reason) return;
    const url = `incidents/${encodeURIComponent(incident.id)}/batches/${encodeURIComponent(id)}/abort/`;
    recovery.submit("POST", url, { expected_incident_revision: incident.revision, reason }, () => {
      setAbortOpen(false);
      setAbortReason("");
      setAbortConfirm(false);
      finishedRef.current();
    });
  }

  const tone = result?.target_status === "Resolved" ? "progress" : "info";
  const hasFailures = (result?.counts.Failed ?? 0) > 0;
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
    {hasFailures && active && (failurePage > 0 || result.counts.Failed > failurePageSize) && (
      <nav aria-label="Batch failure pages" className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" className="secondary" disabled={failurePage === 0 || recovery.busy}
          onClick={() => changeFailurePage(failurePage - 1)}>Previous</button>
        <span className="text-sm" role="status">Page {failurePage + 1}</span>
        <button type="button" className="secondary" disabled={!rows || !result.failures_truncated || recovery.busy}
          onClick={() => changeFailurePage(failurePage + 1)}>Next</button>
      </nav>
    )}
    {hasFailures && !rows && <p className="mt-2 text-sm" role="status">Loading batch failures…</p>}
    {rows?.length > 0 && <ul className="mt-3 divide-y divide-neutral-200 rounded-lg border border-neutral-200 bg-white px-3 text-[#171717]">
      {rows.map((row) => <li key={row.ticket} className="py-2.5 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>Ticket {row.ticket} · {(row.failure_code || "UNKNOWN").replaceAll("_", " ")} ({row.attempts} {row.attempts === 1 ? "attempt" : "attempts"})</span>
          {active && <button type="button" className="secondary" disabled={recovery.busy} onClick={() => openRetry(row.ticket)}>Retry item</button>}
        </div>
        {retryingTicket?.id === row.ticket && <form className="mt-3 grid gap-2" onSubmit={submitRetry}>
          {retryingTicket.loading && <p role="status">Checking ticket revision…</p>}
          {retryingTicket.error && <p role="alert">{retryingTicket.error}</p>}
          {retryingTicket.revision && <>
            <p className="text-sm text-neutral-600">Current status: {retryingTicket.status} (revision {retryingTicket.revision})</p>
            <label>Retry reason<input value={retryReason} onChange={(e) => setRetryReason(e.target.value)} maxLength={500} required /></label>
          </>}
          <div className="flex flex-wrap gap-2">
            {retryingTicket.revision && <button type="submit" className="primary" disabled={recovery.busy || !retryReason.trim()}>Confirm retry</button>}
            <button type="button" className="secondary" onClick={() => { clearRetry(); recovery.clearError(); }}>Cancel</button>
          </div>
        </form>}
      </li>)}
    </ul>}
    {error && <p role="alert" className="mt-2">{error}</p>}
    {recovery.error && <p role="alert" className="mt-2">{recovery.error}</p>}
    <div className="mt-3 flex flex-wrap gap-2">
      <button type="button" className={emphasizeReconcile ? "primary" : "secondary"} data-tone={emphasizeReconcile ? "info" : undefined}
        disabled={!active || reconciling} onClick={reconcile}>
        {reconciling ? "Reconciling…" : "Reconcile batch"}
      </button>
      {active && hasFailures && !abortOpen && <button type="button" className="secondary" disabled={recovery.busy} onClick={() => {
        recovery.clearError();
        clearRetry();
        setAbortOpen(true);
      }}>
        Abort batch
      </button>}
    </div>
    {active && abortOpen && <form className="mt-3 grid gap-3 rounded-lg border border-neutral-200 bg-white p-4 text-[#171717]" onSubmit={submitAbort}>
      <p className="text-sm text-neutral-600">Aborting unlocks this incident while keeping already-succeeded tickets and their history intact.</p>
      <label>Abort reason<input value={abortReason} onChange={(e) => setAbortReason(e.target.value)} maxLength={500} required /></label>
      <label className="checkbox-row">
        <input type="checkbox" checked={abortConfirm} onChange={(e) => setAbortConfirm(e.target.checked)} required />
        Confirm aborting this failed batch
      </label>
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="primary" disabled={recovery.busy || !abortConfirm || !abortReason.trim()}>Confirm abort</button>
        <button type="button" className="secondary" onClick={() => { setAbortOpen(false); setAbortConfirm(false); setAbortReason(""); recovery.clearError(); }}>Cancel</button>
      </div>
    </form>}
  </section>;
}

function Preview({ incident, action, refresh }) {
  const path = `incidents/${encodeURIComponent(incident.id)}/${action}/`;
  const preview = useApi(path);
  function reload() {
    preview.retry();
    refresh();
  }

  if (!preview.result || preview.error || preview.refreshing) {
    return <RequestState {...preview} retry={reload} loading="Checking member status…" />;
  }
  const data = preview.result;
  if (data.revision !== incident.revision) {
    return <RequestState error="This incident changed. Reload it to review the latest members." retry={reload} />;
  }
  return <PreviewForm key={data.preview_key} incident={incident} action={action} path={path} data={data} reload={reload} />;
}

function PreviewForm({ incident, action, path, data, reload }) {
  const mutation = useIncidentMutation();
  const [previewOpened, setPreviewOpened] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [noteError, setNoteError] = useState("");
  const resolving = action === "resolve";
  const resuming = action === "start" && incident.state === "In Progress";
  const canSubmit = data.can_submit && previewOpened && confirmed && !mutation.busy;
  const zeroTransitions = data.can_submit && data.eligible.length === 0;
  return <form className="mt-6 grid gap-3 rounded-xl border border-neutral-200 p-5" onSubmit={(event) => {
    event.preventDefault();
    if (!canSubmit) return;
    const note = resolving ? String(new FormData(event.currentTarget).get("note") || "").trim() : "";
    if (resolving && !note) {
      setNoteError("Enter a resolution note.");
      return;
    }
    setNoteError("");
    mutation.submit("POST", path, {
      expected_revision: data.revision, preview_key: data.preview_key, resolution_note: note,
    }, reload);
  }}>
    <h2 className="text-lg font-semibold">{resuming ? "Resume incident start" : resolving ? "Resolve incident" : "Start incident work"}</h2>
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
    {resolving && <label>Shared resolution note
      <textarea name="note" maxLength={2000} required aria-describedby="batch-resolution-note-help" />
      <span id="batch-resolution-note-help" className="mt-1 block font-normal text-neutral-600">
        {zeroTransitions ? "This note is recorded with the incident closeout." : "This note appears in the history of tickets resolved by this batch."}
      </span>
    </label>}
    {noteError && <p role="alert" className="feedback">{noteError}</p>}
    <label className="checkbox-row">
      <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} required />
      Confirm the reviewed member list
    </label>
    {!incident.tickets.length && <p className="text-sm text-neutral-600">Link at least one ticket before starting or resolving this incident.</p>}
    {data.blocked.length > 0 && <p className="text-sm text-neutral-600">Start work on the blocked tickets or unlink them before resolving the incident.</p>}
    {!data.can_submit && incident.tickets.length > 0 && !data.blocked.length && (
      <p className="text-sm text-neutral-600">
        {resuming && data.blocked_reason === "INCIDENT_LOCKED"
          ? "Resume is available after an aborted start when Open member tickets remain. Otherwise start or unlink the Open member ticket individually."
          : "This incident is unavailable for this action."}
        {" "}<button type="button" className="secondary ml-2" onClick={reload}>Reload incident</button>
      </p>
    )}
    {zeroTransitions && (
      <p className="text-sm text-neutral-600">{resolving
        ? "All member tickets are already resolved. Confirm to close the incident."
        : "Every member ticket has already started or resolved."}</p>
    )}
    <button className="primary justify-self-start" disabled={!canSubmit}>
      {resuming ? "Resume start" : `Confirm ${action}`}
    </button>
    {mutation.error && <p role="alert" className="feedback">{mutation.error} <button type="button" className="secondary ml-2" onClick={reload}>Reload incident</button></p>}
  </form>;
}

export function BatchWork({ incident, refresh }) {
  if (incident.active_batch) return <Progress key={incident.active_batch} incident={incident} id={incident.active_batch} finished={refresh} />;
  if (incident.state === "Resolved") {
    return <p className="mt-4 text-sm text-neutral-600">Completed {formatLocalDate(incident.completed_at)}</p>;
  }
  const start = incident.state === "Open" || (incident.state === "In Progress" && incident.tickets.some((ticket) => ticket.status === "Open"));
  const action = start ? "start" : "resolve";
  return <Preview key={`${incident.id}:${incident.revision}:${action}`} incident={incident} action={action} refresh={refresh} />;
}
