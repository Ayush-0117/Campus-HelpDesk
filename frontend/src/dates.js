export function formatLocalDate(iso, fallback = "Unknown") {
  if (!iso) return fallback;
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? fallback
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function toIsoOrNull(localValue) {
  if (!localValue) return null;
  const date = new Date(localValue);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

export function parsePage(params) {
  const value = Number(params.get("page") || 1);
  return Number.isInteger(value) && value >= 1 ? value : 1;
}
