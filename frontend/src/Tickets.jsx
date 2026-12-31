import { useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { useAccount } from "./auth.js";
import { adminWorkspace, api } from "./api.js";
import { Badge } from "./Badge.jsx";
import { formatLocalDate } from "./dates.js";
import { Triage } from "./Triage.jsx";
import { StatusAction, TicketHistory } from "./TicketWorkflow.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";

function EvidenceTile({ url, name }) {
  const [broken, setBroken] = useState(false);
  return (
    <a href={url} target="_blank" rel="noreferrer" className="block overflow-hidden rounded-lg border border-neutral-200 hover:bg-neutral-50">
      {broken
        ? <div className="flex aspect-square w-full items-center justify-center bg-neutral-50 p-3 text-center text-sm text-neutral-600">Preview unavailable</div>
        : <img src={url} alt={name} className="aspect-square w-full border-b border-neutral-200 bg-neutral-50 object-contain" onError={() => setBroken(true)} />}
      <span className="block px-3 py-2 text-sm underline underline-offset-4">Open {name.toLowerCase()}<span className="sr-only"> (opens in a new tab)</span></span>
    </a>
  );
}

export function TicketDetail() {
  const user = useAccount();
  const { id } = useParams();
  const { state } = useLocation();
  const request = useApi(`tickets/${encodeURIComponent(id)}/`);
  const evidence = useApi(`tickets/${encodeURIComponent(id)}/files/`);
  const history = useApi(`tickets/${encodeURIComponent(id)}/history/`);
  const ticket = request.result;
  const latest = history.result?.items.at(-1);
  const staleView = history.result?.consistent && ticket
    && (latest?.revision !== ticket.revision || latest?.status !== ticket.status);
  const rawBack = typeof state?.back === "string" && /^\/(?![/\\])/.test(state.back)
    ? state.back
    : "";
  const defaultBack = adminWorkspace ? "/support/tickets" : (state?.filters ? `/tickets?${state.filters}` : "/tickets");
  const back = rawBack || defaultBack;
  const backLabel = back.startsWith("/support/incidents")
    ? "Back to incident"
    : back.startsWith("/support/review")
      ? "Back to duplicate review"
      : back.startsWith("/support/tickets")
        ? "Back to support tickets"
        : back.startsWith("/support")
          ? "Back to dashboard"
          : "Back to tickets";

  function refresh() {
    request.retry();
    history.retry();
  }

  return <div className="max-w-[720px]">
    <Link className="inline-flex min-h-11 items-center text-sm underline underline-offset-4" to={back}>{backLabel}</Link>
    {state?.created && <p className="feedback mb-5" data-tone="progress" role="status"><span aria-hidden="true" className="campus-check">✓</span>Ticket submitted.</p>}
    {!ticket ? <>
      <h1 className="break-words">Ticket details</h1>
      <RequestState {...request} loading="Loading ticket details…" />
    </> : <>
      <h1 className="break-words">{ticket.title}</h1>
      {request.error && <RequestState {...request} />}
      <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
        <Badge value={ticket.status} />
        <span>Ticket {ticket.id}</span>
        <time dateTime={ticket.created_at}>{formatLocalDate(ticket.created_at)}</time>
      </div>
      <dl className="mt-6 grid gap-4 rounded-xl border border-neutral-200 p-5 sm:grid-cols-2">
        <div><dt>Category</dt><dd>{ticket.category}</dd></div>
        {ticket.subcategory && <div><dt>Subtype</dt><dd>{ticket.subcategory}</dd></div>}
        {ticket.other_category && <div><dt>Other category</dt><dd className="break-words">{ticket.other_category}</dd></div>}
        <div className="sm:col-span-2"><dt>Requester email</dt><dd className="break-all">{ticket.requester_email}</dd></div>
        {ticket.location && <div className="sm:col-span-2"><dt>Location</dt><dd className="break-words">{ticket.location}</dd></div>}
      </dl>
      {ticket.follow_up_of && <p className="mt-3 text-sm">Follow-up to ticket {ticket.follow_up_of}</p>}
      {Boolean(ticket.can_follow_up) && <Link className="secondary mt-4" to={`/tickets/new?follow_up_of=${encodeURIComponent(id)}`}>Create follow-up</Link>}
      <h2 className="mt-7 text-lg font-semibold">Description</h2>
      <p className="mt-2 whitespace-pre-wrap break-words">{ticket.description}</p>
      {user.capabilities.read_all_tickets && ["Open", "In Progress"].includes(ticket.status)
        && <Link className="secondary mt-4" to={`/support/review/${encodeURIComponent(id)}`}>Review related reports</Link>}
      {history.result && !history.result.consistent && <p role="alert" className="feedback mt-5">
        The ticket status and history disagree. Contact support to review it.
      </p>}
      {staleView && <div role="status" className="feedback mt-5">
        <p>The ticket changed while this page was loading.</p>
        <button className="secondary mt-3" type="button" onClick={refresh}>Refresh ticket</button>
      </div>}
      {user.capabilities.read_all_tickets && history.result && !history.error && !staleView && <StatusAction key={`${id}-${ticket.revision}`}
        ticket={ticket} consistent={history.result.consistent} refresh={refresh} />}
      {user.capabilities.read_all_tickets && history.result?.consistent && !history.error && !staleView && <Triage key={`${id}:${ticket.revision}`} ticket={ticket} />}
      <h2 className="mt-7 text-lg font-semibold">History</h2>
      {history.result ? <>
        {history.error && <RequestState {...history} />}
        <TicketHistory history={history.result} />
      </> : <RequestState {...history} loading="Loading history…" />}
      <h2 className="mt-7 text-lg font-semibold">Images</h2>
      {!evidence.result ? <RequestState {...evidence} loading="Loading images…" /> : <>
        {evidence.error && <RequestState {...evidence} />}
        {evidence.result.length === 0
        ? <p className="mt-2 text-sm text-neutral-600">No images attached.</p>
        : <ul className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {evidence.result.map((image) => {
            const url = `${api.defaults.baseURL}tickets/${encodeURIComponent(id)}/files/${encodeURIComponent(image.id)}/`;
            return <li key={image.id}><EvidenceTile url={url} name={image.name} /></li>;
          })}
        </ul>}
      </>}
    </>}
  </div>;
}
