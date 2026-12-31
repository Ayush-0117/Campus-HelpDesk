import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { useAccount } from "./auth.js";
import { api, message } from "./api.js";
import { RequestState } from "./RequestState.jsx";
import { useApi } from "./requests.js";
import { newRequestId } from "./requestId.js";

const imageTypes = ["image/jpeg", "image/png", "image/webp"];
const maxImages = 5;
const maxImageBytes = 5 * 1024 * 1024;

function ImagePreview({ url }) {
  return url ? <img src={url} alt="" className="h-14 w-14 shrink-0 rounded-lg border border-neutral-200 object-cover" /> : null;
}

function pendingKey(storageName, key) {
  try {
    if (key === undefined) return sessionStorage.getItem(storageName);
    sessionStorage.setItem(storageName, key);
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
  const storageName = `campus-submission:${user.uuid}:${parent || "new"}`;
  const [recovery, setRecovery] = useState(() => pendingKey(storageName));
  const attempt = useRef(null);
  const saving = useRef(false);
  const mountedRef = useRef(true);
  const uploadControllerRef = useRef(null);
  const catalog = useApi("categories/");
  const categories = catalog.result ?? [];
  const [category, setCategory] = useState("");
  const [titleText, setTitleText] = useState("");
  const [descText, setDescText] = useState("");
  const [dirty, setDirty] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fields, setFields] = useState({});
  const [images, setImages] = useState([]);
  const [imageError, setImageError] = useState("");
  const [savedSubmission, setSavedSubmission] = useState(null);
  const ticketId = savedSubmission?.id;
  const [recoveryError, setRecoveryError] = useState("");
  const [checking, setChecking] = useState(false);
  const errorSummary = useRef(null);
  const uploadAlert = useRef(null);
  const previewUrlsRef = useRef(new Set());

  useEffect(() => {
    const urls = previewUrlsRef.current;
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      uploadControllerRef.current?.abort();
      for (const url of urls) URL.revokeObjectURL(url);
      urls.clear();
    };
  }, []);

  useEffect(() => {
    if (error) errorSummary.current?.focus();
  }, [error]);

  const hasFailedImages = images.some((item) => item.state === "Failed");
  useEffect(() => {
    if (hasFailedImages && ticketId && !busy) uploadAlert.current?.focus();
  }, [hasFailedImages, ticketId, busy]);

  useEffect(() => {
    const shouldWarn = (dirty && !ticketId) || hasFailedImages;
    if (!shouldWarn) return undefined;
    function onBeforeUnload(event) {
      event.preventDefault();
      event.returnValue = "";
    }
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [dirty, ticketId, hasFailedImages]);

  async function checkSubmission() {
    const key = recovery;
    if (!key) return;
    setChecking(true);
    setRecoveryError("");
    try {
      const { data } = await api.get("tickets/submission/", { headers: { "Idempotency-Key": key } });
      if (mountedRef.current) setSavedSubmission({ id: data.id, key });
    } catch (failure) {
      if (!mountedRef.current) return;
      setRecoveryError(failure.response?.status === 404
        ? "No saved ticket was found yet. Re-enter the same details to retry this submission."
        : message(failure));
    } finally {
      if (mountedRef.current) setChecking(false);
    }
  }

  function clearSubmission(key) {
    if (!key) return;
    try {
      if (sessionStorage.getItem(storageName) === key) sessionStorage.removeItem(storageName);
    } catch {
      // The form can still recover in-page when storage is unavailable.
    }
    setRecovery((current) => current === key ? null : current);
  }

  function selectImages(files) {
    if (busy) return;
    const selected = Array.from(files);
    let remaining = maxImages - images.length;
    const accepted = [];
    const skipped = [];
    for (const file of selected) {
      if (!imageTypes.includes(file.type)) {
        skipped.push(`${file.name} — only JPEG, PNG, or WebP allowed`);
      } else if (file.size > maxImageBytes) {
        skipped.push(`${file.name} — exceeds 5 MB`);
      } else if (remaining <= 0) {
        skipped.push(`${file.name} — maximum 5 images`);
      } else {
        remaining -= 1;
        const previewUrl = URL.createObjectURL(file);
        previewUrlsRef.current.add(previewUrl);
        accepted.push({ file, previewUrl, id: newRequestId(), state: "Ready", progress: 0 });
      }
    }
    if (accepted.length) {
      setImages((current) => [...current, ...accepted]);
      setDirty(true);
    }
    setImageError(skipped.length ? skipped.join("; ") : "");
  }

  async function uploadImages(id) {
    let failed = false;
    uploadControllerRef.current?.abort();
    const controller = new AbortController();
    uploadControllerRef.current = controller;
    for (const image of images.filter((item) => item.state !== "Attached")) {
      if (controller.signal.aborted) return false;
      const update = (changes) => {
        if (mountedRef.current) {
          setImages((current) => current.map((item) => (item.id === image.id ? { ...item, ...changes } : item)));
        }
      };
      const parts = new FormData();
      parts.append("file", image.file);
      parts.append("upload_id", image.id);
      update({ state: "Uploading", progress: 0, error: "" });
      try {
        await api.post(`tickets/${encodeURIComponent(id)}/files/`, parts, {
          signal: controller.signal,
          onUploadProgress(progressEvent) {
            if (progressEvent.total) {
              const pct = Math.min(100, Math.round((progressEvent.loaded / progressEvent.total) * 100));
              update({ progress: pct });
            }
          },
        });
        update({ state: "Attached", progress: 100 });
      } catch (failure) {
        if (controller.signal.aborted) return false;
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
    let id = ticketId;
    let key = savedSubmission?.key;
    try {
      if (!id) {
        const values = Object.fromEntries(new FormData(event.currentTarget));
        const payload = Object.fromEntries(Object.entries(values).map(([key, value]) => [key, String(value).trim()]));
        if (!payload.title || !payload.description || !payload.category || (payload.category === "Other" && !payload.other_category)) {
          setError("Check the required fields below.");
          setFields({
            ...(!payload.title ? { title: ["This field may not be blank."] } : {}),
            ...(!payload.description ? { description: ["This field may not be blank."] } : {}),
            ...(!payload.category ? { category: ["Choose a category."] } : {}),
            ...(payload.category === "Other" && !payload.other_category ? { other_category: ["Enter a name for the Other category."] } : {}),
          });
          return;
        }
        if (parent) payload.follow_up_of = parent;
        const signature = JSON.stringify(payload);
        if (attempt.current?.signature !== signature) {
          attempt.current = { signature, key: recovery || newRequestId() };
        }
        key = attempt.current.key;
        pendingKey(storageName, key);
        const { data } = await api.post("tickets/", payload, {
          headers: { "Idempotency-Key": key },
        });
        if (!mountedRef.current) return;
        id = data.id;
        setSavedSubmission({ id, key });
      }
      if (await uploadImages(id) && mountedRef.current) {
        clearSubmission(key);
        setDirty(false);
        navigate(`/tickets/${encodeURIComponent(id)}`, { state: { created: true } });
      }
    } catch (failure) {
      if (!mountedRef.current) return;
      setError(message(failure));
      setFields(failure.response?.data?.error?.fields ?? {});
      const status = failure.response?.status;
      const code = failure.response?.data?.error?.code;
      // A validation rejection on a retry cannot rule out a previous commit.
      if (!id && key && recovery !== key && [400, 404, 413, 415].includes(status)) {
        clearSubmission(key);
        attempt.current = null;
      } else if (status === 409 && code === "IDEMPOTENCY_CONFLICT") {
        setError('Details changed after a previous attempt. Choose "Start a separate report" above or restore the original details.');
        setRecovery(key);
      } else if (!id && key) {
        setRecovery(key);
      }
    } finally {
      saving.current = false;
      if (mountedRef.current) setBusy(false);
    }
  }

  function fieldState(name, help) {
    const describedBy = fields[name] ? [help, `issue-${name}`].filter(Boolean).join(" ") : help;
    return { "aria-invalid": fields[name] ? true : undefined, "aria-describedby": describedBy };
  }

  const subtypes = categories.find((item) => item.name === category)?.subcategories ?? [];
  return <div className="max-w-[760px]">
    <h1>{parent ? "Create follow-up" : "Report an issue"}</h1>
    {parent && <p className="mt-1 text-sm text-neutral-600">Follow-up to resolved ticket {parent}</p>}
    <p className="mt-2 text-sm text-neutral-600">Tell campus support what happened, where it happened, and how to reproduce it.</p>
    {!ticketId && !catalog.result && <RequestState {...catalog} loading="Loading categories…" />}
    {!ticketId && catalog.result?.length === 0 && <p className="feedback mt-4" role="status">No ticket categories are available. <button type="button" className="secondary ml-2" onClick={catalog.retry}>Check again</button></p>}
    {recovery && !ticketId && <div className="feedback mt-4">
      <p>A previous submission may have been saved. Check it before starting a different report.</p>
      <div className="mt-2 flex flex-wrap gap-2">
        <button type="button" className="secondary" disabled={busy || checking} onClick={checkSubmission}>Check previous submission</button>
        <button type="button" className="secondary" disabled={busy || checking} onClick={() => {
          clearSubmission(recovery);
          attempt.current = null;
          setRecoveryError("");
          setError("");
          setFields({});
        }}>Start a separate report</button>
      </div>
      {recoveryError && <p className="mt-2 text-sm" role="status">{recoveryError}</p>}
    </div>}
    <form noValidate className="mt-6 rounded-2xl border border-neutral-200 p-5 md:p-7" onSubmit={submit} onChange={() => setDirty(true)}>
      {error && <div className="feedback mb-5" role="alert" ref={errorSummary} tabIndex={-1}>
        <p>{error}</p>
        {Object.entries(fields).map(([field, issues]) => <p key={field} id={`issue-${field}`}>{field.replaceAll("_", " ")} — {[issues].flat().join(" ")}</p>)}
      </div>}
      <fieldset disabled={busy || Boolean(ticketId)} className="grid gap-5">
        <legend className="mb-4 text-lg font-semibold">Issue details</legend>
        <div>
          <label htmlFor="issue-field-title">Title</label>
          <input id="issue-field-title" name="title" {...fieldState("title", "title-count")} value={titleText}
            onChange={(e) => setTitleText(e.target.value)}
            placeholder="Example: Exam portal shows an error when I sign in" required maxLength={140} autoComplete="off" />
          <span id="title-count" className="mt-1 block text-right text-xs font-normal text-neutral-600">{titleText.length} / 140</span>
        </div>
        <div>
          <label htmlFor="issue-field-description">Description</label>
          <textarea id="issue-field-description" name="description" {...fieldState("description", "description-help")} value={descText}
            onChange={(e) => setDescText(e.target.value)} required maxLength={5000} rows={5} />
          <span id="description-help" className="mt-1 flex flex-wrap justify-between gap-2 text-xs font-normal text-neutral-600">
            <span>Include what you tried, what you expected, what happened, and when it started.</span>
            <span>{descText.length} / 5000</span>
          </span>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label htmlFor="issue-field-category">Category</label>
            <select id="issue-field-category" name="category" {...fieldState("category")} disabled={!categories.length} value={category} onChange={(event) => setCategory(event.target.value)} required>
              <option value="">Choose a category</option>
              {categories.map(({ name }) => <option key={name}>{name}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="issue-field-subtype">Subtype <span className="optional">(optional)</span></label>
            <select id="issue-field-subtype" name="subcategory" key={category} disabled={!category} {...fieldState("subcategory", "subtype-help")}>
              <option value="">Choose a subtype</option>
              {subtypes.map((subtype) => <option key={subtype}>{subtype}</option>)}
            </select>
            <span id="subtype-help" className="mt-1 block text-xs font-normal text-neutral-600">Pick the specific service or symptom.</span>
          </div>
        </div>
        {category === "Other" && <label>Other category name
          <input name="other_category" {...fieldState("other_category")} required maxLength={100} placeholder="Name the service or area" />
        </label>}
        <label>Location <span className="optional">(optional)</span><input name="location" {...fieldState("location")} placeholder="Building, room, or website" maxLength={140} /></label>
        <div>
          <label htmlFor="issue-field-email">Requester email</label>
          <input id="issue-field-email" name="requester_email" {...fieldState("requester_email", "email-help")} type="email" value={user.email} readOnly required />
          <span id="email-help" className="mt-1 block text-xs font-normal text-neutral-600">Matches your signed-in account.</span>
        </div>
      </fieldset>
      <div
        role="group"
        aria-labelledby="image-attachments-heading"
        onDragEnter={(event) => { event.preventDefault(); if (!busy) setDragActive(true); }}
        onDragOver={(event) => { event.preventDefault(); if (!busy) setDragActive(true); }}
        onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setDragActive(false); }}
        onDrop={(event) => {
          event.preventDefault();
          setDragActive(false);
          selectImages(event.dataTransfer.files);
        }}
        className={`mt-7 rounded-xl border p-4 ${dragActive ? "border-[#2563eb] bg-[#edf4ff]" : "border-neutral-200"}`}
      >
        <h2 id="image-attachments-heading" className="mb-2 text-lg font-semibold">Image attachments <span className="optional text-sm">(optional)</span></h2>
        <p id="image-help" className="mb-3 text-sm text-neutral-600">
          Choose or drop up to five JPEG, PNG or WebP images, 5 MB each. Remove passwords and personal details from screenshots.
        </p>
        <label className={`secondary ${busy || images.length >= maxImages ? "cursor-not-allowed opacity-50" : "cursor-pointer"} focus-within:outline-[3px] focus-within:outline-offset-[3px] focus-within:outline-[#2563eb]`}>
          Choose images
          <input type="file" className="sr-only" multiple accept="image/jpeg,image/png,image/webp"
            onChange={(event) => { selectImages(event.target.files); event.target.value = ""; }} disabled={busy || images.length >= maxImages} aria-describedby="image-help" />
        </label>
        {imageError && <p className="mt-3 text-sm" role="alert">{imageError}</p>}
        {images.length > 0 && <ul className="mt-3 divide-y divide-neutral-200">
          {images.map((image) => <li key={image.id} className="flex items-center gap-3 py-3">
            <ImagePreview url={image.previewUrl} />
            <div className="min-w-0 grow">
              <p className="break-all text-sm font-medium">{image.file.name}</p>
              <p className="text-sm text-neutral-600" aria-live="polite">
                {image.error || (image.state === "Uploading" && image.progress > 0 ? `Uploading (${image.progress}%)` : image.state)}
              </p>
            </div>
            {image.state !== "Attached" && <button type="button" className="secondary" disabled={busy}
              aria-label={`Remove ${image.file.name}`}
              onClick={() => {
                if (image.previewUrl) {
                  URL.revokeObjectURL(image.previewUrl);
                  previewUrlsRef.current.delete(image.previewUrl);
                }
                setImages((current) => current.filter((item) => item.id !== image.id));
              }}>Remove</button>}
          </li>)}
        </ul>}
      </div>
      {ticketId && !busy && <p ref={uploadAlert} tabIndex={-1} className="feedback mt-4" role="status">
        {images.some((image) => image.state !== "Attached")
          ? `Ticket ${ticketId} is saved. You can retry the remaining images or open the ticket.`
          : `Ticket ${ticketId} is saved. Open the ticket to view it.`}
      </p>}
      <div className="mt-6 flex flex-wrap items-center gap-4">
        <button className="primary" type="submit" disabled={busy || checking || (!ticketId && !categories.length) || (Boolean(ticketId) && !images.some((image) => image.state !== "Attached"))}>
          {busy ? (ticketId ? "Retrying…" : "Submitting…") : ticketId ? "Retry images" : "Submit ticket"}
        </button>
        {ticketId && !busy && <Link className="inline-flex min-h-[44px] items-center underline underline-offset-4"
          onClick={() => clearSubmission(savedSubmission.key)} to={`/tickets/${encodeURIComponent(ticketId)}`}>Open ticket</Link>}
      </div>
    </form>
  </div>;
}
