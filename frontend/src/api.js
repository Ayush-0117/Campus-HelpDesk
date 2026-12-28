import axios from "axios";

export const api = axios.create({
  baseURL: "/api/",
  timeout: 26000,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});

export function csrfToken() {
  return document.cookie.split("; ").find((item) => item.startsWith("csrftoken="))?.slice(10) ?? "";
}

export function message(error) {
  return error.response?.data?.error?.message ?? "The request did not complete. Try again.";
}

api.interceptors.response.use(response => response, error => {
  if ([401, 403].includes(error.response?.status) && error.config?.url !== "me/") {
    window.dispatchEvent(new Event("campus-session-check"));
  }
  return Promise.reject(error);
});
