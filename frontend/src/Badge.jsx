const tones = {
  Open: "neutral",
  "In Progress": "info",
  Resolving: "info",
  Resolved: "progress",
  Published: "progress",
  "Restoration update": "progress",
  Urgent: "urgent",
  "Urgent alert": "urgent",
  High: "high",
  Medium: "attention",
  Maintenance: "attention",
  "Investigation update": "info",
  Low: "neutral",
};

export function Badge({ value, children }) {
  return <span className="status" data-tone={tones[value]}>{children ?? value}</span>;
}
