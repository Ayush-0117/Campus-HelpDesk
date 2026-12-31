import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, message } from "./api.js";
import { Badge } from "./Badge.jsx";
import { formatLocalDate, parsePage, toIsoOrNull } from "./dates.js";
import { SupportTabs } from "./SupportTabs.jsx";
import { useApi } from "./requests.js";
import { RequestState } from "./RequestState.jsx";
import { services, useIncidentMutation } from "./incidentForms.js";

const types = ["Announcement", "Outage", "Maintenance", "Investigation update", "Restoration update", "Urgent alert"];
const reportLabels = {
  verified_start: "Verified start", root_cause: "Confirmed root cause", resolution_actions: "Resolution actions",
  preventive_steps: "Prevention and follow-up", service: "Service", area: "Affected area",
  unique_reporters: "Distinct reporters", restored_at: "Verified restoration",
};

function Article({ item, hideHeading = false }) {
  const dateLabel = item.published_at
    ? formatLocalDate(item.published_at)
    : item.state === "Archived"
      ? "Archived before publishing"
      : "Draft";
  return <article className="mt-4 max-w-[720px] rounded-xl border border-neutral-200 p-5">
    {!hideHeading && <h2 className="text-xl font-semibold">{item.headline}</h2>}
    <p className={`${hideHeading ? "" : "mt-2 "}flex flex-wrap items-center gap-2 text-sm text-neutral-600`}>
      {item.kind === "Notice" && item.notice_type ? <Badge value={item.notice_type} /> : <span>{item.kind}</span>}
      <span aria-hidden="true">·</span>
      <span>{dateLabel}</span>
    </p>
    <p className="mt-4 whitespace-pre-wrap break-words">{item.body}</p>
    {item.kind === "Report" && <dl className="mt-4 grid gap-3">{Object.entries(item.report_fields || {}).map(([key, value]) => {
      let display = value;
      if (key === "service" && services[value]) display = services[value];
      else if (key === "restored_at" && value && value !== "Unknown") display = formatLocalDate(value, value);
      return <div key={key}><dt>{reportLabels[key] || key}</dt><dd className="whitespace-pre-wrap break-words">{display}</dd></div>;
    })}</dl>}
  </article>;
}

export function PublicationList({ kind, editor = false }) {
  const [params, setParams] = useSearchParams();
  const actual = editor ? (params.get("kind") || "Notice") : kind;
  const page = parsePage(params);
  const prefix = editor ? "/support/publications" : (actual === "Report" ? "/reports" : "/notices");
  const query = useApi(editor ? "support/publications/" : "publications/", new URLSearchParams({ kind: actual, page }).toString());
  return <>
    {editor && <SupportTabs />}
    <h1>{editor ? "Publications" : actual === "Report" ? "Reports" : "Notices"}</h1>
    {editor && <div className="mt-4 flex flex-wrap items-end gap-3">
      <label>Kind<select value={actual} onChange={(e) => setParams({ kind: e.target.value })}>
        <option>Notice</option><option>Report</option></select></label>
      <Link className="primary" to={`${prefix}/new?kind=${encodeURIComponent(actual)}`}>Create draft</Link>
    </div>}
    {!query.result ? <RequestState {...query} loading="Loading publications…" /> : <>
      {query.error && <RequestState {...query} />}
      {query.result.items.length ? <ul className="mt-5 divide-y divide-neutral-200 rounded-xl border border-neutral-200">
        {query.result.items.map((item) => <li key={item.id}>
          <Link className="block px-4 py-3 hover:bg-neutral-50" to={`${prefix}/${encodeURIComponent(item.id)}?kind=${encodeURIComponent(actual)}`}>
            <span className="block font-semibold hover:underline hover:underline-offset-4">{item.headline}</span>
            <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-neutral-600">
              {Boolean(item.pinned) && <span>Pinned</span>}
              {editor ? <><Badge value={item.state} /><span>{item.audience}</span>{item.department && <span>{item.department}</span>}{actual === "Notice" && item.notice_type && <span>{item.notice_type}</span>}</> : (actual === "Notice" && item.notice_type && <Badge value={item.notice_type} />)}
              {item.published_at && <span>{formatLocalDate(item.published_at)}</span>}
            </span>
          </Link>
        </li>)}
      </ul> : <p className="mt-5 rounded-xl border border-neutral-200 p-6" role="status">No {actual.toLowerCase()}s are available.</p>}
      {(page > 1 || query.result.has_more) && <nav aria-label="Publication pages" className="mt-4 flex items-center gap-3">
        <button type="button" className="secondary" disabled={page <= 1} onClick={() => { setParams({ kind: actual, page: page - 1 }); window.scrollTo?.(0, 0); }}>Previous</button>
        <span className="text-sm">Page {page}</span>
        <button type="button" className="secondary" disabled={!query.result.has_more} onClick={() => { setParams({ kind: actual, page: page + 1 }); window.scrollTo?.(0, 0); }}>Next</button>
      </nav>}
    </>}
  </>;
}

export function PublicationDetail({ kind, editor = false }) {
  const { id } = useParams();
  const [params] = useSearchParams();
  const activeKind = editor ? (params.get("kind") || "Notice") : kind;
  const result = useApi(
    `${editor ? "support/" : ""}publications/${encodeURIComponent(id)}/`,
    new URLSearchParams({ kind: activeKind }).toString(),
  );
  if (!result.result) return <>
    {editor && <SupportTabs />}
    <h1>{editor ? "Publication details" : (activeKind === "Report" ? "Report details" : "Notice details")}</h1>
    <RequestState {...result} loading="Loading publication…" />
  </>;
  return editor
    ? <>
      {result.error && <RequestState {...result} />}
      <Editor key={`${id}:${result.result.revision}`} item={result.result} refresh={result.retry} />
    </>
    : <>
      <Link className="inline-flex min-h-11 items-center text-sm underline underline-offset-4"
        to={activeKind === "Report" ? "/reports" : "/notices"}>
        Back to {activeKind === "Report" ? "reports" : "notices"}
      </Link>
      <h1 className="mt-2 break-words">{result.result.headline}</h1>
      {result.error && <RequestState {...result} />}
      <Article item={result.result} hideHeading />
    </>;
}

export function Editor({ item, refresh }) {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const archiveDialog = useRef(null);
  const previewRef = useRef(null);
  const previewTimerRef = useRef(null);
  const previewSeqRef = useRef(0);
  const previewControllerRef = useRef(null);
  const mountedRef = useRef(true);
  const [kind, setKind] = useState(item?.kind || params.get("kind") || "Notice");
  const [audience, setAudience] = useState(item?.audience || "All");
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [formError, setFormError] = useState("");
  const mutation = useIncidentMutation();
  const [confirmed, setConfirmed] = useState(false);
  const [archiveOpen, setArchiveOpen] = useState(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      previewControllerRef.current?.abort();
      clearTimeout(previewTimerRef.current);
    };
  }, []);

  function invalidatePreview() {
    previewSeqRef.current += 1;
    previewControllerRef.current?.abort();
    previewControllerRef.current = null;
    clearTimeout(previewTimerRef.current);
    setPreviewLoading(false);
    setPreviewError("");
    setFormError("");
    setPreview(null);
    setConfirmed(false);
  }

  function focusPreview() {
    clearTimeout(previewTimerRef.current);
    previewTimerRef.current = setTimeout(() => {
      previewRef.current?.focus();
      previewRef.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
    }, 0);
  }

  async function readForm(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const headline = String(form.get("headline") || "").trim();
    const body = String(form.get("body") || "").trim();
    const department = String(form.get("department") || "").trim();
    const incident = String(form.get("incident") || "").trim();
    if (!headline || !body) {
      setFormError("Enter both a headline and public summary.");
      return;
    }
    if (audience === "Department" && !department) {
      setFormError("Enter the target department.");
      return;
    }
    if (kind === "Report" && !incident) {
      setFormError("Enter the resolved incident ID.");
      return;
    }
    const rawExpiry = String(form.get("expires_at") || "");
    const expiresAt = rawExpiry ? toIsoOrNull(rawExpiry) : null;
    if (rawExpiry && !expiresAt) {
      setFormError("Enter a valid date and time.");
      return;
    }
    const values = {
      kind, headline, body, audience, department,
      incident, pinned: form.has("pinned"),
      notice_type: String(form.get("notice_type") || "Announcement"),
      expires_at: expiresAt,
    };
    if (kind === "Report") {
      values.report_fields = Object.fromEntries(
        ["verified_start", "root_cause", "resolution_actions", "preventive_steps"]
          .map((k) => [k, String(form.get(k) || "").trim()]),
      );
      if (Object.values(values.report_fields).some((text) => !text)) {
        setFormError("Complete all reviewed report fields.");
        return;
      }
      invalidatePreview();
      setFormError("");
      const seq = previewSeqRef.current;
      const controller = new AbortController();
      previewControllerRef.current = controller;
      setPreviewLoading(true);
      try {
        const { data } = await api.post(
          "support/publications/preview/",
          { ...(item ? { publication_id: item.id } : {}), expected_revision: item?.revision || 0, values },
          { signal: controller.signal },
        );
        if (!mountedRef.current || controller.signal.aborted || seq !== previewSeqRef.current) return;
        setPreview({ values: data.values, report_facts: data.report_facts, token: data.preview_token });
        focusPreview();
      } catch (failure) {
        if (!mountedRef.current || controller.signal.aborted || seq !== previewSeqRef.current) return;
        setPreviewError(message(failure));
      } finally {
        if (mountedRef.current && seq === previewSeqRef.current) {
          setPreviewLoading(false);
          previewControllerRef.current = null;
        }
      }
      return;
    }
    invalidatePreview();
    setFormError("");
    setPreview({ values, report_facts: null, token: null });
    focusPreview();
  }

  function write(action, confirmFlag = confirmed) {
    const payload = {
      action,
      expected_revision: item?.revision || 0,
      confirmed: confirmFlag,
      ...(action === "archive" ? {} : { values: preview.values }),
      ...(action === "publish" && kind === "Report" && preview?.token ? { preview_token: preview.token } : {}),
    };
    mutation.submit(
      item ? "PATCH" : "POST",
      item ? `support/publications/${encodeURIComponent(item.id)}/` : "support/publications/",
      payload,
      (result) => {
        archiveDialog.current?.close();
        if (item) refresh();
        else navigate(`/support/publications/${encodeURIComponent(result.id)}?kind=${encodeURIComponent(kind)}`);
      },
    );
  }

  const expiry = item?.expires_at ? new Date(item.expires_at) : null;
  const localExpiry = expiry && !Number.isNaN(expiry.getTime())
    ? new Date(expiry.getTime() - expiry.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
    : "";

  return <div className="max-w-[720px]">
    <SupportTabs />
    <Link className="inline-flex min-h-11 items-center underline underline-offset-4" to={`/support/publications?kind=${encodeURIComponent(kind)}`}>
      Back to publications
    </Link>
    <h1 className="mt-2">{item ? `${item.state} ${kind.toLowerCase()}` : "Create draft"}</h1>
    {item?.state === "Archived" ? <Article item={item} /> : <>
      <form className="mt-4" onSubmit={readForm} onChange={invalidatePreview}>
        <fieldset disabled={mutation.busy} className="m-0 grid min-w-0 gap-3 border-0 p-0">
          <label>Kind<select value={kind} disabled={Boolean(item)} onChange={(e) => { invalidatePreview(); setKind(e.target.value); }}><option>Notice</option><option>Report</option></select></label>
          <label>Headline<input name="headline" required maxLength={140} defaultValue={item?.headline} /></label>
          <label>Public summary<textarea name="body" required maxLength={5000} rows={4} defaultValue={item?.body} /></label>
          <label>Audience<select value={audience} onChange={(e) => { invalidatePreview(); setAudience(e.target.value); }}>{["All", "Students", "Staff", "Department"].map((v) => <option key={v}>{v}</option>)}</select></label>
          {audience === "Department" && <label>Department<input name="department" required maxLength={80} defaultValue={item?.department} /></label>}
          <label>Incident ID {kind === "Notice" && <span className="optional">(optional)</span>}<input name="incident" required={kind === "Report"} maxLength={140} defaultValue={item?.incident || params.get("incident") || ""} /></label>
          {kind === "Notice" ? <label>Notice type<select name="notice_type" defaultValue={item?.notice_type}>{types.map((v) => <option key={v}>{v}</option>)}</select></label> :
            ["verified_start", "root_cause", "resolution_actions", "preventive_steps"].map((key, i) => <label key={key}>{reportLabels[key]}
              <textarea name={key} required rows={3} maxLength={key === "verified_start" ? 100 : key === "root_cause" ? 1000 : 2000} defaultValue={item?.report_fields?.[key] || (i < 2 ? "Unknown" : "")} /></label>)}
          <label>Expiry <span className="optional">(optional, local time)</span><input type="datetime-local" name="expires_at" defaultValue={localExpiry} aria-describedby="expiry-help" />
            <span id="expiry-help" className="mt-1 block text-xs font-normal text-neutral-600">Leave blank to keep published until archived.</span>
          </label>
          <label className="checkbox-row"><input type="checkbox" name="pinned" defaultChecked={Boolean(item?.pinned)} /> Pin publication</label>
          {formError && <p role="alert" className="feedback">{formError}</p>}
          {previewError && <p role="alert" className="feedback">{previewError} {item && <button type="button" className="secondary ml-2" onClick={refresh}>Reload publication</button>}</p>}
          <div className="flex flex-wrap gap-3">
            <button className="secondary" disabled={previewLoading || mutation.busy}>
              {previewLoading ? "Checking incident facts…" : "Preview publication"}
            </button>
            {item && <button type="button" className="secondary" disabled={mutation.busy} onClick={() => { mutation.clearError(); setArchiveOpen(true); archiveDialog.current?.showModal(); }}>
              Archive
            </button>}
          </div>
        </fieldset>
      </form>
      {preview && <section ref={previewRef} tabIndex={-1} className="mt-6">
        <h2 className="text-lg font-semibold">Preview</h2>
        <Article item={{
          ...preview.values,
          published_at: item?.published_at,
          state: item?.state,
          report_fields: preview.values.kind === "Report"
            ? { ...preview.values.report_fields, ...preview.report_facts }
            : undefined,
        }} />
        <p className="mt-2 text-sm text-neutral-600">Audience · {preview.values.audience} {preview.values.department}</p>
        {item && <label className="checkbox-row mt-2">
          <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
          I reviewed this public content and audience
        </label>}
        <div className="mt-3 flex flex-wrap gap-3">
          {item?.state !== "Published" && <button type="button" className="secondary" disabled={mutation.busy} onClick={() => write("save")}>Save draft</button>}
          {item && <button type="button" className="primary" disabled={!confirmed || mutation.busy} onClick={() => write("publish")}>
            {item.state === "Published" ? "Publish correction" : "Publish"}
          </button>}
        </div>
      </section>}
      {item && <dialog ref={archiveDialog} onClose={() => { setArchiveOpen(false); mutation.clearError(); }} aria-labelledby="archive-title"
        className="campus-dialog rounded-xl bg-white p-6 shadow-lg backdrop:bg-black/25">
        <h2 id="archive-title" className="text-lg font-semibold">Archive {kind.toLowerCase()}?</h2>
        <p className="mt-2 text-sm text-neutral-600">
          {item.state === "Draft"
            ? "Archived drafts cannot be published or edited again."
            : "Archived publications are removed from public reader lists and cannot be edited again."}
        </p>
        {mutation.error && <p role="alert" className="feedback mt-3">{mutation.error} <button type="button" className="secondary ml-2" onClick={refresh}>Reload publication</button></p>}
        <div className="mt-4 flex flex-wrap gap-3">
          <button type="button" className="primary" disabled={mutation.busy} onClick={() => write("archive", true)}>Confirm archive</button>
          <button type="button" className="secondary" onClick={() => { mutation.clearError(); archiveDialog.current?.close(); }}>Cancel</button>
        </div>
      </dialog>}
      {!archiveOpen && mutation.error && <p role="alert" className="feedback mt-3">{mutation.error} {item && <button type="button" className="secondary ml-2" onClick={refresh}>Reload publication</button>}</p>}
    </>}
  </div>;
}
