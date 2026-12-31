import { Link, useSearchParams } from "react-router-dom";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { Badge } from "./Badge.jsx";
import { SearchField } from "./SearchField.jsx";
import { formatLocalDate, parsePage } from "./dates.js";

const statuses = ["Open", "In Progress", "Resolved"];

export default function TicketList() {
  const [search, setSearch] = useSearchParams();
  const page = parsePage(search);
  const ownQuery = new URLSearchParams(search);
  ownQuery.set("scope", "mine");
  if (search.has("page")) ownQuery.set("page", String(page));
  const list = useApi("tickets/", ownQuery.toString());
  const catalog = useApi("categories/");
  const selectedCategory = search.get("category") || "";
  const hasFilters = Boolean(search.get("q") || selectedCategory || search.get("status"));

  function change(name, value, replace = false) {
    setSearch((prev) => {
      const next = new URLSearchParams(prev);
      if (name !== "page") next.delete("page");
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    }, { replace });
    if (name === "page") window.scrollTo?.(0, 0);
  }

  return <>
    <header className="flex flex-wrap items-center justify-between gap-4">
      <h1>My tickets</h1>
      <Link className="primary" to="/tickets/new">Report an issue</Link>
    </header>
    <div className="mt-6 grid grid-cols-1 items-end gap-4 sm:grid-cols-3">
      <SearchField label="Search titles" value={search.get("q") || ""} onSearch={(value) => change("q", value, true)} />
      <label className="min-w-0">Category
        <select value={selectedCategory} onChange={(event) => change("category", event.target.value)}>
          <option value="">All categories</option>
          {selectedCategory && !catalog.result && <option>{selectedCategory}</option>}
          {catalog.result?.map(({ name }) => <option key={name}>{name}</option>)}
        </select>
      </label>
      <label className="min-w-0">Status
        <select value={search.get("status") || ""} onChange={(event) => change("status", event.target.value)}>
          <option value="">All statuses</option>
          {statuses.map((status) => <option key={status}>{status}</option>)}
        </select>
      </label>
    </div>
    {catalog.error && <RequestState {...catalog} />}
    {!list.result ? <RequestState {...list} /> : <>
      {list.error && <RequestState {...list} />}
      {list.result.items.length === 0
        ? <div className="mt-6 rounded-xl border border-neutral-200 p-6" role="status">
            <p>{hasFilters ? "No tickets match these filters." : "No tickets yet."}</p>
            {hasFilters
              ? <button type="button" className="secondary mt-3" onClick={() => setSearch({})}>Clear filters</button>
              : <Link className="primary mt-3" to="/tickets/new">Report an issue</Link>}
          </div>
        : <ul className="mt-6 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
          {list.result.items.map((ticket) => <li key={ticket.id}>
            <Link className="flex flex-col gap-2 px-4 py-4 hover:bg-neutral-50 sm:flex-row sm:items-center sm:justify-between sm:gap-3"
              state={{ filters: search.toString() }} to={`/tickets/${encodeURIComponent(ticket.id)}`}>
              <span className="min-w-0 break-words">
                <span className="block font-medium hover:underline hover:underline-offset-4">{ticket.title}</span>
                <span className="block text-sm text-neutral-600">{ticket.category} · {formatLocalDate(ticket.created_at)}</span>
              </span>
              <span className="shrink-0"><Badge value={ticket.status} /></span>
            </Link>
          </li>)}
        </ul>}
      {(page > 1 || list.result.has_more) && <nav aria-label="Ticket pages" className="mt-4 flex items-center gap-3">
        <button type="button" className="secondary" disabled={page <= 1} onClick={() => change("page", page - 1)}>Previous</button>
        <span className="text-sm">Page {page}</span>
        <button type="button" className="secondary" disabled={!list.result.has_more} onClick={() => change("page", page + 1)}>Next</button>
      </nav>}
    </>}
  </>;
}
