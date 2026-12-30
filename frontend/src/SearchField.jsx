import { useEffect, useRef, useState } from "react";

export function SearchField({ label, value, onSearch, placeholder }) {
  const [draft, setDraft] = useState(value);
  const timer = useRef(null);
  const inputRef = useRef(null);
  const lastEmittedRef = useRef(value);
  const submit = useRef(onSearch);
  useEffect(() => { submit.current = onSearch; }, [onSearch]);
  useEffect(() => {
    if (value !== lastEmittedRef.current && document.activeElement !== inputRef.current) {
      clearTimeout(timer.current);
      setDraft(value);
      lastEmittedRef.current = value;
    }
  }, [value]);
  useEffect(() => () => clearTimeout(timer.current), []);

  return <label>{label}
    <input ref={inputRef} type="search" value={draft} maxLength={140} placeholder={placeholder} onChange={(event) => {
      const next = event.target.value;
      setDraft(next);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => {
        lastEmittedRef.current = next;
        submit.current(next);
      }, 300);
    }} />
  </label>;
}
