import { useRef, useState } from "react";

import { api, message } from "./api.js";
import { newRequestId } from "./requestId.js";

export const services = { ordinary: "Ordinary application", shared_lab: "Shared lab",
  campus_identity: "Campus identity", live_exam: "Live exam system" };
export const severities = { minor: "Minor inconvenience", degraded: "Degraded", blocked: "Blocked", outage: "Complete outage" };
export const urgencies = { routine: "Routine", day: "Deadline within a day", active: "Active exam or critical deadline" };
export const priorityBands = ["Low", "Medium", "High", "Urgent"];

export function useIncidentMutation() {
  const attempt = useRef(null);
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(method, url, data, done) {
    if (pending.current) return;
    const signature = JSON.stringify([method, url, data]);
    if (attempt.current?.signature !== signature) {
      attempt.current = { signature, key: newRequestId() };
    }
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      const response = await api.request({
        method, url, data, headers: { "Idempotency-Key": attempt.current.key },
      });
      attempt.current = null;
      done(response.data);
    } catch (failure) {
      const fields = failure.response?.data?.error?.fields;
      setError(fields ? Object.values(fields).flat().join(" ") : message(failure));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return { busy, error, submit };
}
