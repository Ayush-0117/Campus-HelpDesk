import { Link, useSearchParams } from "react-router-dom";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { Badge } from "./Badge.jsx";
import { SearchField } from "./SearchField.jsx";

const statuses = ["Open", "In Progress", "Resolved"];

function localDate(value) {
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function TicketList() {
  const [search, setSearch] = useSearchParams();
  const ownQuery = new URLSearchParams(search);
  ownQuery.set("scope", "mine");
  const list = useApi("tickets/", ownQuery.toString());
  const catalog = useApi("categories/");
  const page = Number(search.get("page") || "1");
  const selectedCategory = search.get("category") || "";

  function change(name, value, replace = false) {
    const next = new URLSearchParams(search);
    if (name !== "page") next.delete("page");
    if (value) next.set(name, value);
    else next.delete(name);
    setSearch(next, { replace });
  }

  return <>
    <header className="flex flex-wrap items-center justify-between gap-4">
      <h1>My tickets</h1>
      <Link className="primary" to="/tickets/new">Report an issue</Link>
    </header>
    <div className="mt-6 flex flex-wrap gap-4">
      <SearchField label="Search titles" value={search.get("q") || ""} onSearch={(value) => change("q", value, true)} />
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
              <Badge value={ticket.status} />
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
