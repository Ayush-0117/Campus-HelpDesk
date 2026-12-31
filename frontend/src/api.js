import axios from "axios";

export const adminWorkspace = document.getElementById("root")?.dataset.workspace === "admin";

export const api = axios.create({
  baseURL: adminWorkspace ? "/admin/api/" : "/api/",
  timeout: 26000,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});

export function csrfToken() {
  const raw = document.cookie.split("; ").find((item) => item.startsWith("csrftoken="))?.slice(10) ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export function message(error) {
  return error.response?.data?.error?.message ?? "The request did not complete. Try again.";
}

let lastForbiddenCheck = 0;

api.interceptors.response.use((response) => response, (error) => {
  const isMe = /^\/?me\/?$/.test(error.config?.url || "");
  const status = error.response?.status;
  const code = error.response?.data?.error?.code;
  const authExpired = status === 401 || (status === 403 && ["UNAUTHENTICATED", "INACTIVE_ACCOUNT"].includes(code));
  const adminForbidden = adminWorkspace && status === 403 && code === "FORBIDDEN" && Date.now() - lastForbiddenCheck > 10_000;
  if (!isMe && (authExpired || adminForbidden)) {
    if (adminForbidden) lastForbiddenCheck = Date.now();
    window.dispatchEvent(new Event("campus-session-check"));
  }
  return Promise.reject(error);
});
