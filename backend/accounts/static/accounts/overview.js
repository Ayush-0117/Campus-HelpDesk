const operations = document.querySelector("#campus-operations");
const status = document.querySelector("#overview-status");
const refresh = document.querySelector("#overview-refresh");
const preview = document.querySelector("#recent-incidents");
const activity = document.querySelector("#resolution-activity");
let lastChecked;
let activeController;

async function read(path, signal) {
  const response = await fetch(path, { cache: "no-store", signal });
  if (response.status === 401 || response.status === 403) {
    const err = new Error("Session expired");
    err.auth = true;
    throw err;
  }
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
  const tones = {
    Urgent: "urgent", High: "high", Medium: "attention", "In Progress": "info",
    Resolving: "info", Resolved: "progress",
  };
  const badgeWrap = document.createElement("div");
  badgeWrap.className = "queue-badges";
  if (item.priority) {
    const pBadge = document.createElement("span");
    pBadge.className = "queue-badge";
    pBadge.dataset.tone = tones[item.priority] || "neutral";
    pBadge.textContent = item.state === "Resolved" ? `Final · ${item.priority}` : item.priority;
    badgeWrap.append(pBadge);
  }
  const sBadge = document.createElement("span");
  sBadge.className = "queue-badge";
  sBadge.dataset.tone = tones[item.state] || "neutral";
  sBadge.textContent = item.state;
  badgeWrap.append(sBadge);
  heading.append(title);
  const meta = document.createElement("span");
  meta.className = "queue-meta";
  const rawTotal = item.reporters;
  const total = typeof rawTotal === "number" && Number.isFinite(rawTotal) ? rawTotal : null;
  meta.textContent = total === null ? "Reporter count unavailable" : `${total} ${total === 1 ? "reporter" : "reporters"}`;
  heading.append(meta);
  link.dataset.tone = tones[item.priority] || tones[item.state] || "neutral";
  link.append(heading, badgeWrap);
  li.append(link);
  return li;
}

function activityColumn(day, peak) {
  const column = document.createElement("li");
  column.tabIndex = 0;
  const date = new Date(day.day + "T00:00:00Z");
  const validDate = !Number.isNaN(date.getTime());
  const weekday = validDate ? date.toLocaleDateString(undefined, { weekday: "short", timeZone: "UTC" }) : String(day.day || "—");
  const reported = Number.isFinite(day.reported) ? day.reported : 0;
  const resolved = Number.isFinite(day.resolved) ? day.resolved : 0;
  const description = `${weekday} (${day.day || "unknown"}): ${reported} reported, ${resolved} resolved`;
  column.setAttribute("aria-label", description);
  const tooltip = document.createElement("span");
  tooltip.className = "activity-tooltip";
  tooltip.setAttribute("aria-hidden", "true");
  tooltip.textContent = `${reported} rep · ${resolved} res`;
  const bars = document.createElement("div");
  bars.className = "activity-bars";
  bars.setAttribute("aria-hidden", "true");
  for (const [kind, value] of [["reported", reported], ["resolved", resolved]]) {
    const bar = document.createElement("span");
    bar.className = kind;
    if (value === 0) {
      bar.style.height = "2px";
      bar.dataset.zero = "true";
    } else {
      bar.style.height = `${Math.max(4, (100 * value) / peak)}%`;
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
    const peak = Math.max(1, ...days.flatMap((day) => [
      Number.isFinite(day.reported) ? day.reported : 0,
      Number.isFinite(day.resolved) ? day.resolved : 0,
    ]));
    updateYAxis(peak);
    activity.replaceChildren(...days.map((day) => activityColumn(day, peak)));
    const checkedDate = counts.as_of ? new Date(counts.as_of) : null;
    if (checkedDate && !Number.isNaN(checkedDate.getTime())) {
      lastChecked = checkedDate.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", timeZoneName: "short" });
      status.textContent = `Checked at ${lastChecked}`;
    } else {
      status.textContent = "Checked time unavailable";
    }
  } catch (failure) {
    if (failure?.name === "AbortError") return;
    if (failure?.auth) {
      lastChecked = undefined;
      for (const item of operations.querySelectorAll("[data-count]")) {
        item.textContent = "—";
      }
      preview?.replaceChildren();
      activity?.replaceChildren();
      status.replaceChildren("Your session expired or access changed. ");
      const signIn = document.createElement("a");
      signIn.href = "/admin/login/";
      signIn.className = "overview-link";
      signIn.textContent = "Sign in again";
      status.append(signIn);
    } else {
      status.textContent = lastChecked ? `Refresh unavailable. Showing data from ${lastChecked}.` : "Live dashboard data is unavailable. Try refreshing.";
    }
  } finally {
    if (activeController === controller) {
      operations.removeAttribute("data-loading");
      refresh.disabled = false;
    }
  }
}

refresh?.addEventListener("click", loadOverview);
loadOverview();
