import { Component } from "react";

const CHUNK_RE = /ChunkLoadError|Failed to fetch dynamically imported module|Importing a module script failed/i;
const RELOAD_KEY = "campus-chunk-reload";
const RELOAD_COOLDOWN_MS = 10_000;

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null, isChunkError: false };
  }

  static getDerivedStateFromError(error) {
    const isChunkError = CHUNK_RE.test(error?.message || "") || CHUNK_RE.test(error?.name || "");
    return { error, isChunkError };
  }

  componentDidCatch(error) {
    const isChunkError = CHUNK_RE.test(error?.message || "") || CHUNK_RE.test(error?.name || "");
    if (isChunkError) {
      try {
        const last = Number(sessionStorage.getItem(RELOAD_KEY) || 0);
        if (!last || Date.now() - last > RELOAD_COOLDOWN_MS) {
          sessionStorage.setItem(RELOAD_KEY, String(Date.now()));
          window.location.reload();
        }
      } catch {
        // Keep the recovery card visible when sessionStorage is unavailable.
      }
    }
  }

  componentDidMount() {
    if (!this.state.error) {
      try {
        const last = Number(sessionStorage.getItem(RELOAD_KEY) || 0);
        if (last && Date.now() - last > RELOAD_COOLDOWN_MS) {
          sessionStorage.removeItem(RELOAD_KEY);
        }
      } catch {
        // Ignore storage errors.
      }
    }
  }

  render() {
    if (!this.state.error) return this.props.children;
    const { outer = false, home = "/" } = this.props;
    const Heading = "h1";
    const body = (
      <section className="mx-auto max-w-lg rounded-xl border border-neutral-200 bg-white p-6" role="alert">
        <Heading className="text-xl font-semibold">Something went wrong</Heading>
        <p className="mt-2 text-sm text-neutral-600">
          {this.state.isChunkError
            ? "A newer version of this page may be available. Reload to continue."
            : "This view could not be displayed right now. Reload the page or return home."}
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button type="button" className="primary" onClick={() => window.location.reload()}>Reload page</button>
          <a className="secondary" href={home}>Go to home</a>
        </div>
      </section>
    );
    const isAdmin = document.getElementById("root")?.dataset.workspace === "admin";
    return outer ? <main id={isAdmin ? "workspace-content" : "main-content"} className="px-5 py-12">{body}</main> : body;
  }
}
