import { Link, useLocation, useParams } from "react-router-dom";
import { useAccount } from "./auth.js";
import { api } from "./api.js";
import { Badge } from "./Badge.jsx";
import { Triage } from "./Triage.jsx";
import { StatusAction, TicketHistory } from "./TicketWorkflow.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";

function localDate(value) {
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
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
  const back = state?.back || (state?.filters ? `/tickets?${state.filters}` : "/tickets");
  function refresh() {
    request.retry();
    history.retry();
  }
  return <div className="max-w-[720px]">
    <Link className="inline-flex min-h-11 items-center text-sm underline underline-offset-4" to={back}>Back to tickets</Link>
    {state?.created && <p className="feedback mb-5" data-tone="progress" role="status"><span aria-hidden="true" className="campus-check">✓</span>Ticket submitted.</p>}
    {!ticket ? <RequestState {...request} /> : <>
      <h1 className="break-words">{ticket.title}</h1>
      <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
        <Badge value={ticket.status} />
        <span>Ticket {ticket.id}</span>
        <time dateTime={ticket.created_at}>{localDate(ticket.created_at)}</time>
      </div>
      <dl className="mt-6 grid gap-4 rounded-xl border border-neutral-200 p-5 sm:grid-cols-2">
        <div><dt>Category</dt><dd>{ticket.category}</dd></div>
        {ticket.other_category && <div><dt>Other category</dt><dd className="break-words">{ticket.other_category}</dd></div>}
        <div><dt>Requester email</dt><dd className="break-all">{ticket.requester_email}</dd></div>
        {ticket.subcategory && <div><dt>Subtype</dt><dd>{ticket.subcategory}</dd></div>}
        {ticket.location && <div><dt>Location</dt><dd className="break-words">{ticket.location}</dd></div>}
      </dl>
      {ticket.follow_up_of && <p>Follow-up to ticket {ticket.follow_up_of}</p>}
      {ticket.status === "Resolved" && <Link className="secondary mt-4" to={`/tickets/new?follow_up_of=${encodeURIComponent(id)}`}>Create follow-up</Link>}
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
      {user.capabilities.read_all_tickets && history.result && !staleView && <StatusAction key={`${id}-${ticket.revision}`}
        ticket={ticket} consistent={history.result.consistent} refresh={refresh} />}
      {user.capabilities.read_all_tickets && <Triage key={id + ticket.revision} ticket={ticket} />}
      <h2 className="mt-7 text-lg font-semibold">History</h2>
      {history.result ? <TicketHistory history={history.result} /> : <RequestState {...history} />}
      <h2 className="mt-7 text-lg font-semibold">Images</h2>
      {!evidence.result ? <RequestState {...evidence} /> : evidence.result.length === 0
        ? <p className="mt-2 text-sm text-neutral-600">No images attached.</p>
        : <ul className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {evidence.result.map((image) => {
            const url = `${api.defaults.baseURL}tickets/${encodeURIComponent(id)}/files/${encodeURIComponent(image.id)}/`;
            return <li key={image.id}>
              <a href={url} target="_blank" rel="noreferrer" className="block overflow-hidden rounded-lg border border-neutral-200">
                <img src={url} alt={image.name} className="aspect-square w-full object-contain" />
                <span className="block px-3 py-2 text-sm underline">Open {image.name.toLowerCase()}</span>
              </a>
            </li>;
          })}
        </ul>}
    </>}
  </div>;
}
