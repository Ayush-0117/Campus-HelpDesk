export function RequestState({ error, retry, loading = "Loading tickets…" }) {
  if (error) {
    return <div role="alert" className="feedback mt-6">
      <p>{error}</p><button type="button" className="secondary mt-3" onClick={retry}>Try again</button>
    </div>;
  }
  return <p role="status" className="mt-6 text-neutral-600">{loading}<span aria-hidden="true" className="campus-skeleton loading-line" /></p>;
}
