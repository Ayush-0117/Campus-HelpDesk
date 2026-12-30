const operations = document.querySelector("#campus-operations");
const status = document.querySelector("#overview-status");
const refresh = document.querySelector("#overview-refresh");
const preview = document.querySelector("#recent-incidents");
const activity = document.querySelector("#resolution-activity");
let lastChecked;

async function read(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error("Dashboard unavailable");
  return response.json();
}

function incidentRow(item) {
  const li = document.createElement("li");
  const link = document.createElement("a");
  link.className = "queue-item";
  link.href = "/admin/support/incidents/" + encodeURIComponent(item.id);
  const heading = document.createElement("div");
  heading.className = "queue-title";
  const title = document.createElement("span");
  title.textContent = item.title;
  const badge = document.createElement("span");
  badge.className = "queue-badge";
  const useState = ["Resolved", "In Progress", "Resolving"].includes(item.state);
  const label = item.state === "Resolved" || (useState && !["Urgent", "High"].includes(item.priority))
    ? item.state : item.priority || item.state;
  const tones = {
    Urgent: "urgent", High: "high", Medium: "attention", "In Progress": "info",
    Resolving: "info", Resolved: "progress",
  };
  badge.dataset.tone = tones[label] || "neutral";
  badge.textContent = label;
  heading.append(title);
  const meta = document.createElement("span");
  meta.className = "queue-meta";
  const total = item.reporters;
  meta.textContent = total === null ? "Reporter count unavailable" : `${total} ${total === 1 ? "reporter" : "reporters"}`;
  heading.append(meta);
  link.dataset.tone = badge.dataset.tone;
  link.append(heading, badge);
  li.append(link);
  return li;
}

function activityColumn(day, peak) {
  const column = document.createElement("li");
  const date = new Date(day.day + "T00:00:00Z");
  const weekday = date.toLocaleDateString(undefined, { weekday: "short", timeZone: "UTC" });
  const description = `${day.day}: ${day.reported} reported, ${day.resolved} resolved`;
  column.setAttribute("aria-label", description);
  column.title = description;
  const bars = document.createElement("div");
  bars.className = "activity-bars";
  bars.setAttribute("aria-hidden", "true");
  for (const kind of ["reported", "resolved"]) {
    const bar = document.createElement("span");
    bar.className = kind;
    bar.style.height = `${100 * day[kind] / peak}%`;
    bars.append(bar);
  }
  const label = document.createElement("span");
  label.textContent = weekday;
  column.append(bars, label);
  return column;
}

async function loadOverview() {
  refresh.disabled = true;
  status.textContent = "Loading live counts and incidents…";
  if (!lastChecked) operations.setAttribute("data-loading", "");
  try {
    const counts = await read(operations.dataset.endpoint);
    for (const item of operations.querySelectorAll("[data-count]")) {
      const count = counts[item.dataset.count];
      item.textContent = Number.isInteger(count) ? count.toLocaleString() : "Unavailable";
    }
    const items = counts.recent_incidents.map(incidentRow);
    if (!items.length) {
      const empty = document.createElement("li");
      empty.textContent = "No incidents have been reported yet.";
      items.push(empty);
    }
    preview.replaceChildren(...items);
    const peak = Math.max(1, ...counts.activity.flatMap(day => [day.reported, day.resolved]));
    activity.replaceChildren(...counts.activity.map(day => activityColumn(day, peak)));
    lastChecked = new Date(counts.as_of).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    status.textContent = `Checked at ${lastChecked}`;
  } catch {
    status.textContent = lastChecked ? `Refresh unavailable. Showing data from ${lastChecked}.` : "Live dashboard data is unavailable. Try refreshing.";
  } finally {
    operations.removeAttribute("data-loading");
    refresh.disabled = false;
  }
}

refresh.addEventListener("click", loadOverview);
loadOverview();
