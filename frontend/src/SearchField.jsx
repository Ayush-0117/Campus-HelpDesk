import { useEffect, useRef, useState } from "react";

export function SearchField({ label, value, onSearch }) {
  const [draft, setDraft] = useState(value);
  const timer = useRef(null);
  const submit = useRef(onSearch);
  useEffect(() => { submit.current = onSearch; }, [onSearch]);
  useEffect(() => {
    clearTimeout(timer.current);
    setDraft(value);
    return () => clearTimeout(timer.current);
  }, [value]);

  return <label>{label}
    <input type="search" value={draft} maxLength={140} onChange={(event) => {
      const next = event.target.value;
      setDraft(next);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => submit.current(next), 300);
    }} />
  </label>;
}
