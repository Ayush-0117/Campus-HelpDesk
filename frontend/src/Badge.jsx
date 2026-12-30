const tones = {
  Open: "neutral",
  "In Progress": "info",
  Resolving: "info",
  Resolved: "progress",
  Published: "progress",
  "Restoration update": "progress",
  Urgent: "urgent",
  "Urgent alert": "urgent",
  Outage: "urgent",
  High: "high",
  Medium: "attention",
  Maintenance: "attention",
  Draft: "attention",
  "Investigation update": "info",
  Announcement: "info",
  Low: "neutral",
  Archived: "neutral",
  "Priority pending": "neutral",
  "Final priority": "neutral",
};

export function Badge({ value, tone, children }) {
  return <span className="status" data-tone={tone || tones[value] || "neutral"}>{children ?? value}</span>;
}
