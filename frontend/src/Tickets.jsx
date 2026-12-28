import { useEffect, useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";

import { useAccount } from "./auth.js";
import { api, message } from "./api.js";
import { Triage } from "./Triage.jsx";
import { StatusAction, TicketHistory } from "./TicketWorkflow.jsx";

const statuses = ["Open", "In Progress", "Resolved"];

export function useApi(path, params = "") {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    setError("");
    api.get(path, { params: new URLSearchParams(params), signal: controller.signal })
      .then(({ data }) => setResult(data))
      .catch((failure) => { if (!controller.signal.aborted) setError(message(failure)); });
    return () => controller.abort();
  }, [path, params, retry]);
  return { result, error, retry: () => setRetry((count) => count + 1) };
}

export function RequestState({ error, retry, loading = "Loading tickets…" }) {
  if (error) {
    return <div role="alert" className="feedback mt-6">
      <p>{error}</p><button className="secondary mt-3" onClick={retry}>Try again</button>
    </div>;
  }
  return <p role="status" className="mt-6 text-neutral-600">{loading}</p>;
}

function localDate(value) {
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function TicketList() {
  const [search, setSearch] = useSearchParams();
  const ownQuery = new URLSearchParams(search);
  ownQuery.set("scope", "mine");
  const list = useApi("tickets/", ownQuery.toString());
  const catalog = useApi("categories/");
  const page = Number(search.get("page") || "1");
  const selectedCategory = search.get("category") || "";

  function change(name, value) {
    const next = new URLSearchParams(search);
    if (name !== "page") next.delete("page");
    if (value) next.set(name, value);
    else next.delete(name);
    setSearch(next);
  }

  return <>
    <header className="flex flex-wrap items-center justify-between gap-4">
      <h1>My tickets</h1>
      <Link className="primary" to="/tickets/new">Report an issue</Link>
    </header>
    <div className="mt-6 flex flex-wrap gap-4">
      <label>Search titles<input type="search" value={search.get("q") || ""}
        onChange={(event) => change("q", event.target.value)} /></label>
      <label className="min-w-40">Category
        <select value={selectedCategory} onChange={(event) => change("category", event.target.value)}>
          <option value="">All categories</option>
          {selectedCategory && !catalog.result && <option>{selectedCategory}</option>}
          {catalog.result?.map(({ name }) => <option key={name}>{name}</option>)}
        </select>
      </label>
      <label className="min-w-40">Status
        <select value={search.get("status") || ""} onChange={(event) => change("status", event.target.value)}>
          <option value="">All statuses</option>
          {statuses.map((status) => <option key={status}>{status}</option>)}
        </select>
      </label>
    </div>
    {catalog.error && <RequestState {...catalog} />}
    {!list.result ? <RequestState {...list} /> : <>
      {list.result.items.length === 0
        ? <p className="mt-6 rounded-xl border border-neutral-200 p-6" role="status">No tickets match these filters.</p>
        : <ul className="mt-6 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
          {list.result.items.map((ticket) => <li key={ticket.id}>
            <Link className="flex flex-wrap items-start justify-between gap-3 px-4 py-4 hover:bg-neutral-50"
              state={{ filters: search.toString() }} to={`/tickets/${encodeURIComponent(ticket.id)}`}>
              <span className="min-w-0 break-words">
                <span className="block font-medium">{ticket.title}</span>
                <span className="block text-sm text-neutral-600">{ticket.category} · {localDate(ticket.created_at)}</span>
              </span>
              <span className="status">{ticket.status}</span>
            </Link>
          </li>)}
        </ul>}
      {(page > 1 || list.result.has_more) && <nav aria-label="Ticket pages" className="mt-4 flex items-center gap-3">
        <button className="secondary" disabled={page <= 1} onClick={() => change("page", page - 1)}>Previous</button>
        <span>Page {page}</span>
        <button className="secondary" disabled={!list.result.has_more} onClick={() => change("page", page + 1)}>Next</button>
      </nav>}
    </>}
  </>;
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
    {state?.created && <p className="feedback mb-5" role="status">Ticket submitted.</p>}
    {!ticket ? <RequestState {...request} /> : <>
      <h1 className="break-words">{ticket.title}</h1>
      <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
        <span className="status">{ticket.status}</span>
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
            const url = `/api/tickets/${encodeURIComponent(id)}/files/${encodeURIComponent(image.id)}/`;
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
