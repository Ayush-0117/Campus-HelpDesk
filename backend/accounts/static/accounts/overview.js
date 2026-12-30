const operations = document.querySelector("#campus-operations");
const status = document.querySelector("#overview-status");
const refresh = document.querySelector("#overview-refresh");
const preview = document.querySelector("#recent-incidents");
const activity = document.querySelector("#resolution-activity");
let lastChecked;
let activeController;

async function read(path, signal) {
  const response = await fetch(path, { cache: "no-store", signal });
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
  column.tabIndex = 0;
  const date = new Date(day.day + "T00:00:00Z");
  const weekday = date.toLocaleDateString(undefined, { weekday: "short", timeZone: "UTC" });
  const description = `${weekday} (${day.day}): ${day.reported} reported, ${day.resolved} resolved`;
  column.setAttribute("aria-label", description);
  const tooltip = document.createElement("span");
  tooltip.className = "activity-tooltip";
  tooltip.setAttribute("aria-hidden", "true");
  tooltip.textContent = `${day.reported} rep · ${day.resolved} res`;
  const bars = document.createElement("div");
  bars.className = "activity-bars";
  bars.setAttribute("aria-hidden", "true");
  for (const kind of ["reported", "resolved"]) {
    const bar = document.createElement("span");
    bar.className = kind;
    if (day[kind] === 0) {
      bar.style.height = "2px";
      bar.dataset.zero = "true";
    } else {
      bar.style.height = `${Math.max(4, (100 * day[kind]) / peak)}%`;
    }
    bars.append(bar);
  }
  const label = document.createElement("span");
  label.textContent = weekday;
  column.append(tooltip, bars, label);
  return column;
}

function updateYAxis(peak) {
  const axis = document.querySelector("#activity-y-axis");
  if (!axis) return;
  const ticks = peak <= 1 ? ["1", "", "0"] : [peak.toLocaleString(), Math.ceil(peak / 2).toLocaleString(), "0"];
  axis.replaceChildren(
    ...(ticks.map((val) => {
      const span = document.createElement("span");
      span.textContent = val;
      return span;
    })),
  );
}

async function loadOverview() {
  if (!operations || !refresh) return;
  activeController?.abort();
  const controller = new AbortController();
  activeController = controller;
  refresh.disabled = true;
  status.textContent = "Loading live counts and incidents…";
  if (!lastChecked) operations.setAttribute("data-loading", "");
  try {
    const counts = await read(operations.dataset.endpoint, controller.signal);
    if (controller.signal.aborted) return;
    for (const item of operations.querySelectorAll("[data-count]")) {
      const count = counts[item.dataset.count];
      item.textContent = Number.isInteger(count) ? count.toLocaleString() : "Unavailable";
    }
    const recent = Array.isArray(counts.recent_incidents) ? counts.recent_incidents : [];
    const items = recent.map(incidentRow);
    if (!items.length) {
      const empty = document.createElement("li");
      empty.textContent = "No incidents have been reported yet.";
      items.push(empty);
    }
    preview.replaceChildren(...items);
    const days = Array.isArray(counts.activity) ? counts.activity : [];
    const peak = Math.max(1, ...days.flatMap((day) => [day.reported, day.resolved]));
    updateYAxis(peak);
    activity.replaceChildren(...days.map((day) => activityColumn(day, peak)));
    lastChecked = new Date(counts.as_of).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", timeZoneName: "short" });
    status.textContent = `Checked at ${lastChecked}`;
  } catch (failure) {
    if (failure?.name === "AbortError") return;
    status.textContent = lastChecked ? `Refresh unavailable. Showing data from ${lastChecked}.` : "Live dashboard data is unavailable. Try refreshing.";
  } finally {
    if (activeController === controller) {
      operations.removeAttribute("data-loading");
      refresh.disabled = false;
    }
  }
}

refresh?.addEventListener("click", loadOverview);
loadOverview();
