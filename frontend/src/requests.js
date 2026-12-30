import { useEffect, useRef, useState } from "react";
import { api, message } from "./api.js";

export function useApi(path, params = "") {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [retry, setRetry] = useState(0);
  const lastPathRef = useRef(path);
  useEffect(() => {
    const controller = new AbortController();
    const pathChanged = lastPathRef.current !== path;
    lastPathRef.current = path;
    if (pathChanged) setResult(null);
    setError("");
    if (!path) {
      setRefreshing(false);
      return () => controller.abort();
    }
    setRefreshing(true);
    api.get(path, { params: new URLSearchParams(params), signal: controller.signal })
      .then(({ data }) => {
        if (!controller.signal.aborted) {
          setResult(data);
          setRefreshing(false);
        }
      })
      .catch((failure) => {
        if (!controller.signal.aborted) {
          setError(message(failure));
          setRefreshing(false);
        }
      });
    return () => controller.abort();
  }, [path, params, retry]);
  return { result, error, refreshing, retry: () => setRetry((count) => count + 1) };
}
