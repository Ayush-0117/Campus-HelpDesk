import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { useAccount } from "./auth.js";
import { api, message } from "./api.js";
import { RequestState } from "./RequestState.jsx";
import { useApi } from "./requests.js";
import { newRequestId } from "./requestId.js";

const imageTypes = ["image/jpeg", "image/png", "image/webp"];
const maxImages = 5;

function ImagePreview({ file }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    const preview = URL.createObjectURL(file);
    setUrl(preview);
    return () => URL.revokeObjectURL(preview);
  }, [file]);
  return url && <img src={url} alt="" className="h-14 w-14 shrink-0 rounded-lg border border-neutral-200 object-cover" />;
}

function pendingKey(storageName, key) {
  try {
    if (key === undefined) return sessionStorage.getItem(storageName);
    if (key) sessionStorage.setItem(storageName, key);
    else sessionStorage.removeItem(storageName);
  } catch {
    // Some browsers disable session storage. In-page retries still work.
  }
  return null;
}

export function NewTicket() {
  const user = useAccount();
  const [params] = useSearchParams();
  const parent = params.get("follow_up_of");
  const navigate = useNavigate();
  const storageName = `campus-submission:${user.uuid}`;
  const [recovery, setRecovery] = useState(() => pendingKey(storageName));
  const attempt = useRef(null);
  const saving = useRef(false);
  const catalog = useApi("categories/");
  const categories = catalog.result ?? [];
  const [category, setCategory] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fields, setFields] = useState({});
  const [images, setImages] = useState([]);
  const [imageError, setImageError] = useState("");
  const [ticketId, setTicketId] = useState("");
  const [recoveryError, setRecoveryError] = useState("");
  const [checking, setChecking] = useState(false);
  const errorSummary = useRef(null);

  useEffect(() => {
    if (error) errorSummary.current?.focus();
  }, [error]);

  async function checkSubmission() {
    setChecking(true);
    setRecoveryError("");
    try {
      const { data } = await api.get("tickets/submission/", { headers: { "Idempotency-Key": recovery } });
      setTicketId(data.id);
    } catch (failure) {
      setRecoveryError(failure.response?.status === 404
        ? "No saved ticket was found yet. Re-enter the same details to retry this submission."
        : message(failure));
    } finally {
      setChecking(false);
    }
  }

  function clearSubmission() {
    pendingKey(storageName, null);
    setRecovery(null);
  }

  function selectImages(files) {
    if (busy) return;
    const selected = Array.from(files);
    const available = maxImages - images.length;
    const valid = selected.filter((file) => imageTypes.includes(file.type) && file.size <= 5 * 1024 * 1024);
    const accepted = valid.slice(0, available);
    setImages((current) => [...current, ...accepted.map((file) => ({
      file, id: newRequestId(), state: "Ready",
    }))]);
    setImageError(accepted.length < selected.length
      ? "Some files were skipped. Attach up to five JPEG, PNG or WebP images, 5 MB each."
      : "");
  }

  async function uploadImages(id) {
    let failed = false;
    for (const image of images.filter((item) => item.state !== "Attached")) {
      const update = (changes) => setImages((current) => current.map((item) =>
        item.id === image.id ? { ...item, ...changes } : item));
      const parts = new FormData();
      parts.append("file", image.file);
      parts.append("upload_id", image.id);
      update({ state: "Uploading", error: "" });
      try {
        await api.post(`tickets/${encodeURIComponent(id)}/files/`, parts);
        update({ state: "Attached" });
      } catch (failure) {
        failed = true;
        const details = failure.response?.data?.error?.fields?.file;
        update({ state: "Failed", error: details?.join(" ") || message(failure) });
      }
    }
    return !failed;
  }

  async function submit(event) {
    event.preventDefault();
    if (saving.current || checking) return;
    saving.current = true;
    setBusy(true);
    setError("");
    setFields({});
    try {
      let id = ticketId;
      if (!id) {
        const values = Object.fromEntries(new FormData(event.currentTarget));
        const payload = Object.fromEntries(Object.entries(values).map(([key, value]) => [key, value.trim()]));
        if (parent) payload.follow_up_of = parent;
        const signature = JSON.stringify(payload);
        if (attempt.current?.signature !== signature) {
          attempt.current = { signature, key: recovery || newRequestId() };
        }
        pendingKey(storageName, attempt.current.key);
        const { data } = await api.post("tickets/", payload, {
          headers: { "Idempotency-Key": attempt.current.key },
        });
        id = data.id;
        setTicketId(id);
      }
      if (await uploadImages(id)) {
        clearSubmission();
        navigate(`/tickets/${encodeURIComponent(id)}`, { state: { created: true } });
      }
    } catch (failure) {
      setError(message(failure));
      setFields(failure.response?.data?.error?.fields ?? {});
      const status = failure.response?.status;
      if (!recovery && [400, 404, 413, 415].includes(status)) {
        clearSubmission();
        attempt.current = null;
      } else if (!ticketId) {
        setRecovery(attempt.current?.key ?? recovery);
      }
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }

  function fieldState(name, help) {
    const describedBy = fields[name] ? [help, `issue-${name}`].filter(Boolean).join(" ") : help;
    return { "aria-invalid": fields[name] ? true : undefined, "aria-describedby": describedBy };
  }

  const subtypes = categories.find((item) => item.name === category)?.subcategories ?? [];
  return <div className="max-w-[760px]">
    <h1>{parent ? "Create follow-up" : "Report an issue"}</h1>
    {parent && <p>Follow-up to resolved ticket {parent}</p>}
    <p className="mt-2 text-sm text-neutral-600">Tell campus support what happened, where it happened, and how to reproduce it.</p>
    {!ticketId && !catalog.result && <RequestState {...catalog} loading="Loading categories…" />}
    {!ticketId && catalog.result?.length === 0 && <p className="feedback mt-4" role="status">No ticket categories are available. <button type="button" className="secondary" onClick={catalog.retry}>Check again</button></p>}
    {recovery && !ticketId && <div className="feedback mt-4">
      <p>A previous submission may have been saved. Check it before starting a different report.</p>
      <button type="button" className="secondary mt-2" disabled={busy || checking} onClick={checkSubmission}>Check previous submission</button>
      <button type="button" className="secondary mt-2 ml-2" disabled={busy || checking} onClick={() => {
        clearSubmission();
        attempt.current = null;
        setRecoveryError("");
        setError("");
      }}>Start a separate report</button>
      {recoveryError && <p role="status">{recoveryError}</p>}
    </div>}
    <form className="mt-6 rounded-2xl border border-neutral-200 p-5 md:p-7" onSubmit={submit}>
      {error && <div className="feedback mb-5" role="alert" ref={errorSummary} tabIndex={-1}>
        <p>{error}</p>
        {Object.entries(fields).map(([field, issues]) => <p key={field} id={`issue-${field}`}>{field.replaceAll("_", " ")} — {[issues].flat().join(" ")}</p>)}
      </div>}
      <fieldset disabled={busy || Boolean(ticketId)} className="grid gap-5">
        <legend className="mb-4 text-lg font-semibold">Issue details</legend>
        <label>Title<input name="title" {...fieldState("title")} placeholder="Example: Exam portal shows an error when I sign in" required maxLength={140} autoComplete="off" /></label>
        <label>Description
          <textarea name="description" {...fieldState("description", "description-help")} required maxLength={5000} rows={5} />
          <span id="description-help" className="mt-1 block font-normal text-neutral-600">Include what you tried, what you expected, what happened, and when it started.</span>
        </label>
        <div className="grid gap-5 sm:grid-cols-2">
          <label>Category
            <select name="category" {...fieldState("category")} disabled={!categories.length} value={category} onChange={(event) => setCategory(event.target.value)} required>
              <option value="">Choose a category</option>
              {categories.map(({ name }) => <option key={name}>{name}</option>)}
            </select>
          </label>
          <label>Subtype <span className="optional">(optional)</span>
            <select name="subcategory" key={category} disabled={!category} {...fieldState("subcategory", "subtype-help")}>
              <option value="">Choose a subtype</option>
              {subtypes.map((subtype) => <option key={subtype}>{subtype}</option>)}
            </select>
            <span id="subtype-help" className="mt-1 block font-normal text-neutral-600">Pick the specific service or symptom.</span>
          </label>
        </div>
        {category === "Other" && <label>Other category name
          <input name="other_category" {...fieldState("other_category")} required maxLength={100} placeholder="Name the service or area" />
        </label>}
        <label>Location <span className="optional">(optional)</span><input name="location" {...fieldState("location")} placeholder="Building, room, or website" maxLength={140} /></label>
        <label>Requester email<input name="requester_email" {...fieldState("requester_email")} type="email" value={user.email} readOnly required /></label>
      </fieldset>
      <fieldset onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
        event.preventDefault();
        selectImages(event.dataTransfer.files);
      }} className="mt-7 border-t border-neutral-200 pt-4">
        <legend className="pr-3 text-lg font-semibold">Image attachments <span className="optional text-sm">(optional)</span></legend>
        <p id="image-help" className="mb-3 text-sm text-neutral-600">
          Choose or drop up to five JPEG, PNG or WebP images, 5 MB each. Remove passwords and personal details from screenshots.
        </p>
        <label className="secondary cursor-pointer focus-within:outline-2 focus-within:outline-offset-2">
          Choose images
          <input type="file" className="sr-only" multiple accept="image/jpeg,image/png,image/webp"
            onChange={(event) => { selectImages(event.target.files); event.target.value = ""; }} disabled={busy || images.length >= maxImages} aria-describedby="image-help" />
        </label>
        {imageError && <p className="mt-3 text-sm" role="alert">{imageError}</p>}
        {images.length > 0 && <ul className="mt-3 divide-y divide-neutral-200">
          {images.map((image) => <li key={image.id} className="flex items-center gap-3 py-3">
            <ImagePreview file={image.file} />
            <div className="min-w-0 grow">
              <p className="break-all text-sm font-medium">{image.file.name}</p>
              <p className="text-sm text-neutral-600" aria-live="polite">{image.error || image.state}</p>
            </div>
            {image.state !== "Attached" && <button type="button" className="secondary" disabled={busy}
              aria-label={`Remove ${image.file.name}`}
              onClick={() => setImages((current) => current.filter((item) => item.id !== image.id))}>Remove</button>}
          </li>)}
        </ul>}
      </fieldset>
      {ticketId && !busy && <p className="feedback mt-4" role="status">Ticket {ticketId} is saved. You can retry the remaining images or open the ticket.</p>}
      <div className="mt-6 flex flex-wrap items-center gap-4">
        <button className="primary" type="submit" disabled={busy || checking || (!ticketId && !categories.length) || (Boolean(ticketId) && !images.some((image) => image.state !== "Attached"))}>
          {busy ? "Submitting…" : ticketId ? "Retry images" : "Submit ticket"}
        </button>
        {ticketId && !busy && <Link className="underline underline-offset-4" onClick={clearSubmission} to={`/tickets/${encodeURIComponent(ticketId)}`}>Open ticket</Link>}
      </div>
    </form>
  </div>;
}
