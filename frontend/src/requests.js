import { useEffect, useState } from "react";
import { api, message } from "./api.js";

export function useApi(path, params = "") {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    setError("");
    if (!path) return () => controller.abort();
    api.get(path, { params: new URLSearchParams(params), signal: controller.signal })
      .then(({ data }) => setResult(data))
      .catch((failure) => { if (!controller.signal.aborted) setError(message(failure)); });
    return () => controller.abort();
  }, [path, params, retry]);
  return { result, error, retry: () => setRetry((count) => count + 1) };
}
