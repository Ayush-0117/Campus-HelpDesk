import { useEffect, useState } from "react";
import { api, message } from "./api.js";

export function useApi(path, params = "") {
  const requestKey = `${path || ""}|${params}`;
  const [prevPath, setPrevPath] = useState(path);
  const [state, setState] = useState({ key: requestKey, result: null, error: "", refreshing: false });
  const [retry, setRetry] = useState(0);

  if (prevPath !== path) {
    setPrevPath(path);
    setState({ key: requestKey, result: null, error: "", refreshing: Boolean(path) });
  }

  useEffect(() => {
    const controller = new AbortController();
    if (!path) {
      return () => controller.abort();
    }
    api.get(path, { params: new URLSearchParams(params), signal: controller.signal })
      .then(({ data }) => {
        if (!controller.signal.aborted) {
          setState({ key: requestKey, result: data, error: "", refreshing: false });
        }
      })
      .catch((failure) => {
        if (!controller.signal.aborted) {
          setState((current) => ({
            key: requestKey,
            result: current.key === requestKey ? current.result : null,
            error: message(failure),
            refreshing: false,
          }));
        }
      });
    return () => controller.abort();
  }, [path, params, requestKey, retry]);

  const isCurrent = state.key === requestKey;
  return {
    result: path && isCurrent ? state.result : null,
    error: path && isCurrent ? state.error : "",
    refreshing: Boolean(path) && (!isCurrent || state.refreshing),
    retry: () => {
      if (path) {
        setState((current) => ({
          key: requestKey,
          result: current.key === requestKey ? current.result : null,
          error: "",
          refreshing: true,
        }));
      }
      setRetry((count) => count + 1);
    },
  };
}
