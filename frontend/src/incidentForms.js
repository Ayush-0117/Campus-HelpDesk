import { useEffect, useRef, useState } from "react";

import { api, message } from "./api.js";
import { newRequestId } from "./requestId.js";

export const services = { ordinary: "Ordinary application", shared_lab: "Shared lab",
  campus_identity: "Campus identity", live_exam: "Live exam system" };
export const severities = { minor: "Minor inconvenience", degraded: "Degraded", blocked: "Blocked", outage: "Complete outage" };
export const urgencies = { routine: "Routine", day: "Deadline within a day", active: "Active exam or critical deadline" };
export const priorityBands = ["Low", "Medium", "High", "Urgent"];

export function flattenFieldErrors(value, prefix = "") {
  if (value == null) return [];
  if (typeof value === "string") return [prefix ? `${prefix}: ${value}` : value];
  if (Array.isArray(value)) return value.flatMap((entry) => flattenFieldErrors(entry, prefix));
  if (typeof value === "object") {
    return Object.entries(value).flatMap(([key, entry]) => {
      const label = key === "values" ? "" : key.replaceAll("_", " ");
      const nextPrefix = label
        ? (prefix ? `${prefix} ${label}` : (typeof entry === "object" && entry !== null && !Array.isArray(entry) ? label : ""))
        : prefix;
      return flattenFieldErrors(entry, nextPrefix);
    });
  }
  return [String(value)];
}

export function useIncidentMutation() {
  const attempt = useRef(null);
  const pending = useRef(false);
  const mountedRef = useRef(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  async function submit(method, url, data, done) {
    if (pending.current) return;
    const signature = JSON.stringify([method, url, data]);
    if (attempt.current?.signature !== signature) {
      attempt.current = { signature, key: newRequestId() };
    }
    pending.current = true;
    if (mountedRef.current) {
      setBusy(true);
      setError("");
    }
    try {
      const response = await api.request({
        method, url, data, headers: { "Idempotency-Key": attempt.current.key },
      });
      attempt.current = null;
      if (mountedRef.current) done(response.data);
    } catch (failure) {
      const fields = failure.response?.data?.error?.fields;
      if (mountedRef.current) {
        const joined = fields ? flattenFieldErrors(fields).filter(Boolean).join(" ") : "";
        setError(joined || message(failure));
      }
    } finally {
      pending.current = false;
      if (mountedRef.current) setBusy(false);
    }
  }

  function clearError() {
    if (mountedRef.current) setError("");
  }

  return { busy, error, submit, clearError };
}
