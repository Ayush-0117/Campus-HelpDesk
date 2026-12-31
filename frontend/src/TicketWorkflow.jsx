import { useEffect, useRef, useState } from "react";

import { api, message } from "./api.js";
import { formatLocalDate } from "./dates.js";
import { newRequestId } from "./requestId.js";

const nextStatus = { Open: "In Progress", "In Progress": "Resolved" };

export function StatusAction({ ticket, consistent, refresh }) {
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [noteInvalid, setNoteInvalid] = useState(false);
  const [busy, setBusy] = useState(false);
  const attempt = useRef(null);
  const pending = useRef(false);
  const mountedRef = useRef(true);
  const status = nextStatus[ticket.status];
  const resolving = status === "Resolved";

  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  async function submit(event) {
    event.preventDefault();
    if (pending.current) return;
    const resolution_note = resolving ? note.trim() : "";
    if (resolving && !resolution_note) {
      setError("Enter a resolution note.");
      setNoteInvalid(true);
      return;
    }
    const command = { status, expected_revision: ticket.revision, resolution_note };
    const signature = JSON.stringify(command);
    if (attempt.current?.signature !== signature) {
      attempt.current = { signature, key: newRequestId() };
    }
    pending.current = true;
    setBusy(true);
    setError("");
    setNoteInvalid(false);
    try {
      await api.patch(`tickets/${encodeURIComponent(ticket.id)}/status/`, command, {
        headers: { "Idempotency-Key": attempt.current.key },
      });
      if (mountedRef.current) refresh();
    } catch (failure) {
      const notes = failure.response?.data?.error?.fields?.resolution_note;
      if (mountedRef.current) {
        setError(notes?.[0] || message(failure));
        setNoteInvalid(Boolean(notes?.length));
      }
    } finally {
      pending.current = false;
      if (mountedRef.current) setBusy(false);
    }
  }

  if (!consistent || !status) return null;
  return <form className="mt-6 rounded-xl border border-neutral-200 p-5" onSubmit={submit}>
    <h2 className="text-lg font-semibold">Update status</h2>
    {resolving && <label className="mt-3 block">
      Resolution note
      <textarea value={note} onChange={(event) => { setNote(event.target.value); setNoteInvalid(false); }} required maxLength={2000}
        rows={3} aria-invalid={noteInvalid || undefined} disabled={busy} aria-describedby="resolution-note-help" />
      <span id="resolution-note-help" className="mt-1 block font-normal text-neutral-600">
        The requester will see this note in the ticket history.
      </span>
    </label>}
    {error && <p role="alert" className="feedback mt-3">{error}</p>}
    <div className="mt-4 flex flex-wrap gap-3">
      <button className="primary" data-tone={resolving ? "progress" : "info"} type="submit" disabled={busy}>
        {busy ? "Saving…" : resolving ? "Resolve ticket" : "Start work"}
      </button>
      {error && <button className="secondary" type="button" onClick={refresh}>Refresh ticket</button>}
    </div>
  </form>;
}

export function TicketHistory({ history }) {
  if (!history.items.length) return <p className="mt-2 text-sm text-neutral-600">No status history is available.</p>;
  return <ol className="mt-3 divide-y divide-neutral-200 rounded-xl border border-neutral-200" aria-label="Ticket history">
    {history.items.map((entry) => <li key={entry.revision} className="px-4 py-3">
      <p className="font-medium">
        {entry.from_status ? `${entry.from_status} → ${entry.status}` : `Created · ${entry.status}`}
      </p>
      <time className="text-sm text-neutral-600" dateTime={entry.occurred_at}>
        {formatLocalDate(entry.occurred_at)}
      </time>
      {entry.resolution_note && <p className="mt-2 whitespace-pre-wrap break-words">{entry.resolution_note}</p>}
    </li>)}
  </ol>;
}
