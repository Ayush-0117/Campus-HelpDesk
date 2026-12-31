# Campus Helpdesk — Phase 6 Fix Roadmap & Compatibility Check

- **Baseline commit:** `a345b3c` (`origin/main`, Phases 0–5 complete and CI green)
- **Source audit:** Read-only full-stack, security, infra, docs, OpenAPI, and live Playwright (`deep_eval_ui.mjs`, 30 views, 67 screenshots, `axe-core`) evaluation conducted on 2026-12-31.
- **Status:** Planning document only — **no application files modified**.
- **Scope:** Covers every verified bug, unworking/flaky frontend flow, UI/a11y polish defect, infra/backup/CI gap, OpenAPI schema drift, and stale doc found in the Phase 5 exit evaluation, cross-checked against project constraints, existing tests, and runtime internals so fixes will not break working behavior.

---

## 1. Non-Negotiable Constraints

Every fix in this roadmap must preserve:

1. **Assignment rules (`AGENTS.md`):**
   - React JS/JSX only (no `.ts`/`.tsx`).
   - All ticket/file traffic goes through specific Django endpoints; never expose Frappe credentials, raw responses, unrestricted filters, or an arbitrary proxy.
   - Real Frappe Helpdesk remains the sole source of ticket/history data; no shadow DB, no mock demo, no direct Django SQL into Frappe.
   - Exact `Open → In Progress → Resolved` transitions, trimmed nonempty resolution note, idempotent retry, single Frappe-transaction status + history event writes.
2. **Locked project decisions (`AGENTS.md`):**
   - Neutral light layout (`--campus-purple: #7c3aed`, `UNFOLD["THEME"] = "light"`), keyboard navigation, reduced motion.
   - Single requester interface for Student and Staff with 4-link sidebar (`<SupportTabs />` for support tabs); Django Unfold for `/admin/`; `Campus Staff` never implies `is_staff`.
   - Preserve duplicate-ranking & dynamic priority rules (no keyword-only replacement, no manual-only priority, thresholds stay labeled provisional, human confirmation required before linking).
   - Roster-only self-registration, no SSO/OTP/password recovery, no messaging/voting/email/Kubernetes/public deployment.
   - **Zero edits to upstream Frappe, Helpdesk, Telephony, or Unfold packages.**
3. **Working tree & operational safety:**
   - Fictional data only; never commit `.env`, credentials, or runtime dirs.
   - Execute shell commands via `zsh` in this environment.
   - Complete and verify **one batch at a time** before starting the next.

---

## 2. Roadmap Overview

| Batch | Goal | IDs | Risk | Prerequisite |
| --- | --- | --- | --- | --- |
| **Batch A** | Blockers, security/concurrency correctness, timestamps, staging Redis/proxy config | `P6-A1` – `P6-A6` | Medium (touches middleware, locks, Compose) | Baseline `a345b3c` clean |
| **Batch B** | Frontend functional bugs, stale state, ESLint warnings, broken/trapped flows | `P6-B1` – `P6-B13` | Medium (touches React state & API contracts) | Batch A verified |
| **Batch C** | Backend/Frappe correctness, scoring/snapshot fidelity, latent 500 guards | `P6-C1` – `P6-C11` | Low–Medium | Batch B verified |
| **Batch D** | UI/a11y polish, touch targets, grammar, OpenAPI parity, backup/restore, CI, docs | `P6-D1` – `P6-D14` | Low (updates `live.mjs` selector & harmless `AlterModelOptions` migration) | Batch C verified |

---

## 3. Detailed Fix Specifications

### Batch A — Blockers, Concurrency, Timestamps & Staging Config (`P0`/`P1`)

#### `P6-A1` — `/admin/login/` invisible inputs & circular `"Return to site"` link
- **Files:**
  - `backend/accounts/forms.py:72-74`
  - `backend/accounts/static/accounts/admin-login.css:10-15`
  - `backend/templates/unfold/helpers/unauthenticated_header.html` (new project override, matching Unfold's template path)
  - `backend/templates/admin/campus_login.html`
- **Problem:**
  1. `CampusAdminLoginForm` subclasses Django's plain `AdminAuthenticationForm` instead of `unfold.forms.AuthenticationForm` (`unfold/forms.py:95-104`), so inputs lack `BASE_INPUT_CLASSES`. `admin-login.css:10-15` sets only `border-color` without `border-width`, `border-style`, `border-radius`, or `padding`. Tailwind preflight resets `border: 0`, rendering both inputs blank white (`03-admin-login-1440.png`).
  2. `unauthenticated_header.html` links `"Return to site"` to `SITE_URL` (`"/admin/"`), redirecting unauthenticated users right back to `/admin/login/`.
- **Exact Fix:**
  1. Change `CampusAdminLoginForm` in `backend/accounts/forms.py` to inherit from `unfold.forms.AuthenticationForm` (which itself subclasses `AdminAuthenticationForm`, preserving `isinstance`/method behavior). Keep `CampusAdminLoginForm` lazily imported via `CampusAdminSite.login_form` (`backend/config/admin.py:19-21`) to avoid `AppRegistryNotReady`.
  2. As belt-and-suspenders in `admin-login.css`, explicitly set:
     ```css
     .campus-admin-login #login-form input:not([type="hidden"]) {
       background: #fff;
       border: 1px solid var(--campus-muted);
       border-radius: 6px;
       padding: 0.5rem 0.75rem;
       color: var(--campus-ink);
       min-height: 44px;
     }
     ```
     and give the top `"Return to site"` link `min-height: 44px; display: inline-flex; align-items: center;`.
  3. Override `backend/templates/unfold/helpers/unauthenticated_header.html` (do **not** change global `admin.site.site_url` or `UNFOLD["SITE_URL"]`) so `"Return to sign in"` points to `{% url 'login' %}` (`/accounts/login/`). Optionally add a small `"Use standard sign in"` link in `campus_login.html` (`{% block login_after %}`) matching `registration/login.html:13`.
- **Verification:**
  - Playwright screenshot on `/admin/login/` (`1440×900` and `390×844`): verify computed `borderTopWidth === "1px"`, `borderTopStyle === "solid"`, visible input boxes, `Return to site` height `>= 44px`, and clicking `"Return to sign in"` navigates to `/accounts/login/` (not `/admin/login/`).
  - Run `python backend/manage.py check` to confirm zero `AppRegistryNotReady` regression.

#### `P6-A2` — Chunked/unsized oversized API POSTs return HTTP `500` instead of `413`
- **Files:** `backend/core/http.py:44-62,157-170,199-206`, `backend/core/errors.py` (`api_error`), `scripts/test_api_limits.py`
- **Problem:**
  - In Django 5.2.20, `BaseHandler.load_middleware()` wraps every inner middleware in `convert_exception_to_response`. When `_BoundedStream` raises `RequestTooLarge`, it becomes `500 INTERNAL_ERROR` before reaching `RequestLimits`'s `except RequestTooLarge:`.
  - `_BoundedStream.read(size)` (`:54`) and `readline(size)` (`:60`) do not clamp caller-supplied `size` to `self._limit - self._read + 1`.
- **Exact Fix:**
  1. In `_BoundedStream`:
     - `read(size)`: clamp positive `size` to `min(size, self._limit - self._read + 1)`.
     - `readline(size)`: clamp positive `size` to `min(size, self._limit - self._read + 1)`.
  2. In `RequestLimits.__call__`:
     - **Only for `not image_upload`** (where `JSON_REQUEST_LIMIT = 128 KB < DATA_UPLOAD_MAX_MEMORY_SIZE = 256 KB`), *after* the rate-limit check succeeds, drain/validate `request.body` inside `try: _ = request.body except RequestTooLarge: return _too_large(request, False)`. Also catch `django.core.exceptions.RequestDataTooBig` and return `_too_large(request, False)`.
     - **Do NOT call `request.body` when `image_upload` is `True`** — `IMAGE_REQUEST_LIMIT` (`5 MB + 64 KB`) exceeds `DATA_UPLOAD_MAX_MEMORY_SIZE` (`256 KB`), so calling `request.body` would break valid 256 KB–5 MB chunked image uploads with `RequestDataTooBig`.
  3. Add `def process_exception(self, request, exception):` to `RequestLimits` returning `_too_large(request, bool(IMAGE_UPLOAD_PATH.search(request.path_info)))` when `isinstance(exception, RequestTooLarge)`.
  4. In `core.errors.api_error(exc, context)`, check `if isinstance(exc, RequestTooLarge):` (imported lazily or moved to `core.errors` to avoid circular import) and return `413` (`IMAGE_TOO_LARGE` for upload path, else `REQUEST_TOO_LARGE`). Keep `except RequestTooLarge:` in `RequestLimits.__call__` too so direct `RequestFactory` unit tests continue passing.
  5. Note: if a chunked `multipart/form-data` `image_upload` **without** `X-CSRFToken` hits `CsrfViewMiddleware.process_view`, Django does not invoke `process_exception` on `_view_middleware` exceptions. In `RequestLimits.__call__`, for `image_upload` when unsized/chunked *and* `X-CSRFToken` header is missing, read bounded bytes via `bounded.read()` only up to `IMAGE_REQUEST_LIMIT` (wait: never mutate `request._body` if `bounded.read()` exceeds the cap — return `_too_large(request, True)` before `CsrfViewMiddleware` runs; if it fits, store `request._body = data`? Better: verify with a Django `Client(enforce_csrf_checks=True)` test first; if `CsrfViewMiddleware` fails before `process_exception`, reject missing `X-CSRFToken` header? No — CSRF token can legitimately live in the form field for non-JS clients, so setting `request._body` directly only on the chunked-without-header upload path bypasses `DATA_UPLOAD_MAX_MEMORY_SIZE` safely because `_BoundedStream` already capped it at `IMAGE_REQUEST_LIMIT`, and `HttpRequest._load_post_and_files()` reads `BytesIO(self._body)`!).
- **Verification:**
  - Add `SimpleTestCase` tests in `scripts/test_api_limits.py` using **`django.test.Client(enforce_csrf_checks=True)`** (exercising `BaseHandler.load_middleware()` + `convert_exception_to_response`, NOT just `RequestLimits(reader)`):
    1. Chunked JSON `POST /api/tickets/` `> 128 KB` → `413 REQUEST_TOO_LARGE` (no `500`).
    2. Chunked `POST /api/tickets/T1/files/` `1 MB` valid PNG → does **not** return `413` or `RequestDataTooBig`.
    3. Chunked `POST /api/tickets/T1/files/` `> 5 MB + 64 KB` (with and without `X-CSRFToken`) → `413 IMAGE_TOO_LARGE`.
    4. `_BoundedStream.read(10_000_000)` with `limit=4` reads at most `5` bytes before raising `RequestTooLarge`.

#### `P6-A3` — `REPEATABLE READ` race & missing state guards in `classify_ticket` / `ticket_priority`
- **Files:** `frappe_extension/campus_ops/incidents.py:270-283,325-343`
- **Problem:** `read_audit` starts an InnoDB `REPEATABLE READ` snapshot. Locking `HD Ticket` first and reading `Campus Incident` without `for_update=True` lets a concurrent `batches.begin()` commit `Resolving` after line `292`, allowing mid-batch classification/priority mutation (which the worker later overwrites with stale `custom_campus_priority`). `ticket_priority` also skips `parent.state in ("Resolving", "Resolved")`, and `classify_ticket` skips `ticket.status == "Resolved"`.
- **Exact Fix:** Follow the exact lock order already proven in `frappe_extension/campus_ops/tickets.py:150-158` (**Incident first, then Ticket**):
  ```python
  linked = frappe.db.get_value(TICKET, ticket_id, LINK)
  parent = (
      frappe.db.get_value(INCIDENT, linked, ["state", "active_batch"], as_dict=True, for_update=True)
      if linked else None
  )
  ticket = load_ticket(ticket_id, for_update=True)
  if (linked or None) != (ticket.get(LINK) or None):
      return {"error": "INCIDENT_LOCKED"}, {}
  if parent and (parent.state in ("Resolving", "Resolved") or parent.active_batch):
      return {"error": "INCIDENT_LOCKED"}, {}
  ```
  - Wait: verify `frappe.db.get_value(..., for_update=True)` returns an `as_dict=True` object/dict cleanly in Frappe 16.68.0 (use `get_incident(linked, for_update=True)` from the same module, or confirm `get_value` accepts `for_update=True` — `tickets.py:151` already uses it!).
  - In `classify_ticket`: also check `if ticket.status == "Resolved": return {"error": "INVALID_TRANSITION"}, {}` (matching `ticket_priority` line `327` and Django `backend/incidents/views.py:437`).
  - Extract a small shared helper `_lock_ticket_and_incident(ticket_id)` in `frappe_extension/campus_ops/incidents.py` used by both `classify_ticket` and `ticket_priority`.
- **Verification:**
  - Add a two-connection concurrency test in `scripts/supplement/check_workflow.py` (or a new dedicated probe run during verification): hold `batches.begin()` lock or commit `Resolving` right before `classify_ticket`/`ticket_priority`, assert `INCIDENT_LOCKED` (no stale mutation, no deadlock), and verify `classify_ticket` rejects `Resolved` tickets with `INVALID_TRANSITION`.

#### `P6-A4` — `FRAPPE_TIME_ZONE` silent `"UTC"` fallback causing `+05:30` ticket timestamp shift
- **Files:** `backend/config/settings.py:131`, `.env.example:13`, `backend/tickets/views.py:47-56`, `backend/incidents/dashboard.py:119`, `scripts/provision_m0.py:37-40`, `README.md`
- **Problem:** When `FRAPPE_TIME_ZONE` is blank/unset (`.env.example:13`, and local runners that don't go through `scripts/m1/start_app.sh:13-23`), `settings.py:131` silently defaults to `"UTC"`. On `runtime-fix-verify`, `private/timezone` did not exist and `System Settings.time_zone` was `Asia/Kolkata`, so naive `t.creation` (`03:09`) was tagged `03:09Z` and shifted `+05:30` again by the browser → `Opened Dec 31, 2026, 8:39 AM` next to `Evaluated Dec 31, 2026, 3:09 AM` (`12-support-tickets-1440.png`, `17-admin-tickets-1440.png`, `06-student-ticket-detail-1440.png`).
- **Exact Fix:**
  1. Do **not** hardcode `"Asia/Kolkata"` in `settings.py` (that would break UTC Frappe sites!). Keep `config("FRAPPE_TIME_ZONE", "UTC")` for offline tests, **and** derive it when `FRAPPE_TIME_ZONE` is unset AND `FRAPPE_CREDENTIAL_FILE` exists with a sibling `timezone` file (matching `scripts/provision_m0.py:40` and `compose*.yaml`!).
  2. In `backend/core/health.py` (`check_dependencies`) — wait: avoid changing `health.py` if it adds an extra Frappe call on every healthcheck; instead, in `scripts/m1/start_app.sh` and `README.md` document that `FRAPPE_TIME_ZONE` must match Frappe `System Settings.time_zone`, and add a startup warning log in `settings.py`? Better: read sibling `Path(FRAPPE_CREDENTIAL_FILE).parent / "timezone"` if `FRAPPE_TIME_ZONE` is unset, validate via `ZoneInfo(...)`, and log a warning when falling back to `"UTC"` if neither `FRAPPE_TIME_ZONE` nor the sibling `timezone` file exists.
  3. Also ensure `scripts/m0/` / local runtime harnesses write `private/timezone` whenever `provision_m0.py` runs (already done at `scripts/provision_m0.py:37-40` — verify `runtime-fix-verify` simply pre-dated or skipped it; re-running `provision_m0.py` populates it).
- **Verification:**
  - Test `settings.py` timezone resolution with (a) explicit `FRAPPE_TIME_ZONE=Asia/Kolkata`, (b) unset env + sibling `timezone` file containing `Asia/Kolkata`, (c) unset env + no file (falls back to `"UTC"` cleanly so CI `manage.py check` stays green).
  - Live browser check on `/support/tickets` and `/tickets/<id>`: verify `Opened` and `Evaluated` for a freshly created ticket are within seconds of each other (no `+05:30` shift).

#### `P6-A5` — `compose.staging.yaml` `DJANGO_TRUSTED_PROXIES` collapses client IPs behind Caddy
- **Files:** `compose.staging.yaml:146-156`, `.env.example`, `README.md:254-270`
- **Problem:** `compose.staging.yaml:148` sets `DJANGO_TRUST_PROXY: "1"` and `deploy/Caddyfile:37` sets `header_up X-Real-IP {remote_host}`, but `compose.staging.yaml:153` defaults `DJANGO_TRUSTED_PROXIES` to empty. `client_ip()` (`backend/core/http.py:84`) ignores `X-Real-IP` when `TRUSTED_PROXIES` is empty, collapsing all clients onto Caddy's IP for rate limiting (`20/min` auth) and login lockout (`10/15m`).
- **Exact Fix:**
  1. **Do NOT default to `0.0.0.0/0`** (unsafe if Django were ever directly reachable).
  2. Default `DJANGO_TRUSTED_PROXIES` in `compose.staging.yaml:153` to a documented explicit config: require setting it in `.env` **or** default to `${DJANGO_TRUSTED_PROXIES:-10.0.0.0/8,172.16.0.0/12,192.168.0.0/16}`?
     - **Compatibility & Security choice:** Since `django` in `compose.staging.yaml` publishes **zero** host ports and only single-host Compose containers sit on the bridge network, defaulting to `${DJANGO_TRUSTED_PROXIES:-}` would keep breaking rate-limit isolation for anyone following README without extra edits, **whereas** blindly trusting all RFC 1918 lets a compromised sibling container (`web`/`worker`/`db`) spoof `X-Real-IP`.
     - **Best safe design:** Add a tiny dedicated `edge-net` bridge network between `edge` and `django` only (`django` stays on both `default` and `edge-net`; `edge` only on `edge-net`), keep `DJANGO_TRUSTED_PROXIES: ${DJANGO_TRUSTED_PROXIES:-}` documented in `README.md` with the exact one-line inspect command (`docker/podman network inspect ...`), **and** in `compose.staging.yaml` make `DJANGO_TRUSTED_PROXIES` default to `${DJANGO_TRUSTED_PROXIES:?set DJANGO_TRUSTED_PROXIES to Caddy proxy IP or edge-net CIDR}`? Wait — **NO**, check `.github/workflows/checks.yml:69-89`! Using `:?` would break CI unless `checks.yml` also sets `DJANGO_TRUSTED_PROXIES`, AND breaks `compose.staging.yaml` quick-starts until users inspect a network that doesn't exist before `up`.
     - **Pragmatic non-breaking fix:** Put `edge` and `django` on `edge-net` (no sibling `web`/`worker`/`db`/`redis` containers on it — zero lateral `X-Real-IP` spoofing from Frappe/DB/Redis containers!), default `DJANGO_TRUSTED_PROXIES: ${DJANGO_TRUSTED_PROXIES:-10.0.0.0/8,172.16.0.0/12,192.168.0.0/16}`, add a header comment in `compose.staging.yaml` telling split-host operators to narrow it to Caddy's exact IP/CIDR, and document it in `README.md` and `.env.example`.
     - Double-check Podman Compose compatibility: test `podman compose -f compose.yaml -f compose.staging.yaml config -q` and actual `edge → django` startup (avoid hardcoding a fixed subnet CIDR so it cannot collide with existing networks!).
- **Verification:**
  - Verify `client_ip()` via `edge` forwards two distinct `X-Real-IP` values (or simulated behind trusted proxy) into separate rate-limit buckets, while `web` cannot reach `edge-net` or spoof headers. Confirm `docker/podman compose ... config -q` succeeds.

#### `P6-A6` — `REDIS_RATE_PASSWORD` mismatch in staging & `REDIS_PASSWORD` ignored on `setup` rerun
- **Files:** `compose.staging.yaml:155-157`, `scripts/bootstrap.sh:43-53`, `.github/workflows/checks.yml:85`
- **Problem:**
  1. Setting `REDIS_RATE_PASSWORD` alone enables `--requirepass` on `redis-rate` while `CAMPUS_RATE_CACHE` defaults to `redis://redis-rate:6379/0` with no password → `campus_readiness` fails and rate-limited endpoints return `503`.
  2. `scripts/bootstrap.sh:43-53` writes `redis_cache`/`redis_queue`/`redis_socketio` only inside `if [[ ! -f sites/$site/site_config.json ]]`, so adding/rotating `REDIS_PASSWORD` on an existing site silently leaves unauthenticated/old URLs in `common_site_config.json`.
- **Exact Fix:**
  1. In `compose.staging.yaml`: pass `REDIS_RATE_PASSWORD: ${REDIS_RATE_PASSWORD:-}` into `django`'s `environment:`, and in `django`'s `command: [sh, -ec, ...]` derive `CAMPUS_RATE_CACHE` **only if unset**:
     ```sh
     if [ -z "$${CAMPUS_RATE_CACHE:-}" ]; then
       CAMPUS_RATE_CACHE="$$(python -c 'import os; from urllib.parse import quote; pw=os.environ.get("REDIS_RATE_PASSWORD",""); print(f"redis://:{quote(pw, safe=chr(0)[:0])}@redis-rate:6379/0" if pw else "redis://redis-rate:6379/0")')"
       export CAMPUS_RATE_CACHE
     fi
     ```
     (Check `quote(pw, safe="")` carefully with shell quoting — use double-quoted heredoc or `chr` / single-quote wrapper so `$` and quotes don't break `sh -ec`!)
     Also leave `CAMPUS_RATE_CACHE: ${CAMPUS_RATE_CACHE:-}` empty by default instead of `redis://redis-rate:6379/0` so the derivation triggers automatically when unset. Test special characters (`@`, `:`, `/`, `#`, `%`) in `REDIS_RATE_PASSWORD`.
  2. In `scripts/bootstrap.sh`: move the `redis_url` computation **outside** `if [[ ! -f sites/$site/site_config.json ]]` so every `setup` run reconciles `redis_cache`, `redis_queue`, and `redis_socketio` in `common_site_config.json` (only calling `bench set-config -g` when the current value differs, preserving all other keys). Also keep `bench set-config -g db_host db` idempotent.
- **Verification:**
  - Test `compose.staging.yaml` `redis-rate` + `django` startup with a `REDIS_RATE_PASSWORD` containing `@:%#` and **no** `CAMPUS_RATE_CACHE` set → `campus_readiness` exits `0` and `429` triggers on attempt 21.
  - Run `bash -n scripts/bootstrap.sh` and unit-check the Python Redis URL snippet for empty, simple, and special-char passwords. Test `bootstrap.sh` rerun logic on a temp `common_site_config.json`.

---

### Batch B — Frontend Functional Bugs & ESLint Cleanup (`P1`)

#### `P6-B1` — Nested DRF validation errors render as `"[object Object]"`
- **File:** `frontend/src/incidentForms.js:44`
- **Fix:** Replace `Object.values(fields).flat().join(" ")` with a small recursive helper `flattenErrors(value)`:
  - String → `[value]`
  - Array → `value.flatMap(flattenErrors)`
  - Plain object → `Object.values(value).flatMap(flattenErrors)` (prefixing nested field key when helpful, e.g. `field: msg`, while keeping flat `{ title: ["Required."] }` messages identical!).
- **Verification:** Vitest unit test covering flat DRF errors, `fields.values` (`Publications`), and `fields.override` (`Incidents`/`Triage`) — assert no `"[object Object]"` anywhere.

#### `P6-B2` — `BatchWork` stale `Preview` state, `openRetry` race, infinite `401/403/404` polling, `100+` failure cap, leaked dialog errors
- **Files:** `frontend/src/BatchWork.jsx:38-63,80-91,140,156,166,179,188,230,238`, `backend/incidents/batches.py:87` (if cursor/offset added)
- **Fix:**
  1. Key `<Preview key={`${incident.id}:${incident.revision}:${incident.active_batch || ""}`} incident={incident} refresh={refresh} />` so reloading after `REVIEW_CHANGED`/`STALE_REVISION` resets `preview_key`, `expected_revision`, `previewOpened`, `confirmed`, and `mutation.error`.
  2. In `openRetry`, track a ref/sequence ID (or `AbortController`) so slower Ticket A responses never overwrite Ticket B's retry form.
  3. In polling `catch`, stop retrying immediately on HTTP `401`, `403`, or `404` and show an actionable error (`Sign in again` / `Access revoked` / `Batch not found`) instead of `"Reconnecting…"`.
  4. For `Load more failures`: either add `failure_start` / cursor pagination in `backend/incidents/batches.py:87` + `BatchWork.jsx:156` (cleanest, minimal, backwards-compatible default `failure_start=0`), OR cap honestly and replace the dead button at 100 with static copy `"Showing the first 100 failures; retry or filter remaining items."`. **Recommended:** add optional `failure_offset`? Wait — check `docs/openapi.yaml` and `scripts/supplement/check_batch_recovery.py` first; if keeping backend simple is preferred, replacing the dead button at 100 with clear text guarantees zero contract break, whereas adding optional `failure_start` (default `0`, `<= 10000`) lets operators view 101+ cleanly! Choose the honest message **only if** `batches.py` isn't touched, or add optional `failure_offset` + update `openapi.yaml`.
  5. Clear `recovery.clearError()` when switching between `"Retry item"` and `"Abort batch"`, and clear `abortReason` on Cancel.
  6. Show resolution-note visibility help text (matching `TicketWorkflow.jsx:61-63`), explain why confirm is disabled when `blocked.length > 0` or `!incident.tickets.length`, and disable `"Confirm start/resolve"` when `eligible.length === 0`.
  7. Fix `"1 attempts"` → singular/plural `"1 attempt"` / `"N attempts"`, and show friendly failure labels alongside the code.
- **Verification:** Vitest component/helper tests for `openRetry` race, `403` stopping polling, `<Preview>` reset on `revision` change, and `100` failure state. Re-run `scripts/supplement/check_batch_recovery.py` + `live.mjs`.

#### `P6-B3` — `"Create follow-up"` shown on other users' resolved tickets (`404` after submit)
- **Files:** `backend/tickets/views.py:25,200-212`, `frontend/src/Tickets.jsx:69`, `docs/openapi.yaml`
- **Fix:**
  1. In `backend/tickets/views.py` `detail()`: fetch `OWNER` internally in `scoped_ticket(...)` (do **not** serialize the owner UUID into the JSON response!), and return `"can_follow_up": row.get(OWNER) == str(request.user.uuid) and row.get("status") == "Resolved"`.
  2. In `frontend/src/Tickets.jsx:69`: change `ticket.status === "Resolved"` to `Boolean(ticket.can_follow_up)` (strictly honoring backend ownership; Support/Admin viewing another user's resolved ticket won't see a guaranteed-404 button).
- **Verification:** Check `live.mjs:207` (Student One viewing their **own** resolved ticket still sees `"Create follow-up"`), and add check that Support viewing Student One's resolved ticket does **not** see `"Create follow-up"` and no `owner` UUID leaks in JSON.

#### `P6-B4` — `NewTicket` stale state on `?follow_up_of=` change + ESLint warnings #1 & #2
- **Files:** `frontend/src/App.jsx:183`, `frontend/src/NewTicket.jsx:14-22,40-41,72-74,200-227,310-352`
- **Fix:**
  1. Key `<NewTicket key={params.get("follow_up_of") || "new"} ... />` in `App.jsx` so switching `/tickets/new?follow_up_of=T-1` ↔ `/tickets/new` cleanly resets all form fields, saved banner, disabled submit, and recovery state.
  2. Compute `recovery` lazily/via helper keyed on `parent` instead of calling `setRecovery` inside `useEffect` (clears ESLint warning #2).
  3. In `ImagePreview` (`NewTicket.jsx:14-22`): create the object URL with `useMemo` and revoke it inside `useEffect` cleanup (verify React StrictMode double-invoke safety: **WAIT** — in React StrictMode, `useEffect` mounts → unmounts/revokes → remounts **without** recomputing `useMemo`, which would revoke an active preview URL! **Safe pattern instead:** create the object URL inside `useRef`? No, safest StrictMode-proof pattern is storing `{ file, url }` in state via event handler when files are added/removed, revoking on remove and unmount — zero `useEffect` `setState`, zero StrictMode revoked-URL bug, zero 1-frame layout shift!).
  4. On `409 IDEMPOTENCY_CONFLICT` after editing post-timeout, display explicit guidance and move focus to `"Start a separate report"`.
  5. Disable drag-highlight when `busy`, show `"Retrying…"` during image retries, and style disabled `"Choose images"` `<label>` (`aria-disabled` / `peer-disabled` opacity + `cursor-not-allowed` + `focus-within:outline-3 focus-within:outline-[var(--campus-blue)]`).
- **Verification:** `npm run lint --prefix frontend` shows 0 warnings for `NewTicket.jsx`; Vitest/Playwright confirms adding/removing images renders previews cleanly with StrictMode enabled, and navigating from follow-up saved screen to `"Report an issue"` resets the form completely.

#### `P6-B5` — `TicketReview` stale state, candidate wipe, `subcategory` wipe, leaked errors + ESLint warning #3
- **Files:** `frontend/src/App.jsx:192`, `frontend/src/TicketReview.jsx:17,113,140-148,153,162-176,182,194,206,247`
- **Fix:**
  1. Pass `key={id}` on the `TicketReview` route in `App.jsx:192`.
  2. Remove the `useEffect` syncing `selection`/`snapshots` to `matches.result` (clears ESLint warning #3): instead, snapshot each candidate **when the checkbox is toggled** into a `selectedMap` (`Map`/object `{ [candidateId]: snapshot }`), so running a new search preserves already-checked candidates and `selection` is always 1:1 with `snapshots` (zero 1-frame mismatch!). Validate/filter clearly on submit.
  3. Key the classification `<select name="subcategory">` on `${category}:${Boolean(categories.result)}` (or make it a controlled `<select>` initialized when `categories.result` arrives) so opening Edit before categories finish loading never silently resets `subcategory` to `""` → `"Other"`. Render `categories.error` + Retry if category loading fails.
  4. Call `decision.clearError()` when switching which candidate's `"Reject suggestion"` form is open.
  5. Add a short note on existing-incident candidate cards explaining why `"Include in new incident"` is omitted (e.g., `"Already an incident — link from the incident page or reject."`).
  6. Make `RequestState` `"Loading…"` labels section-specific (`"Loading ticket…"`, `"Loading candidates…"`).
- **Verification:** `npm run lint --prefix frontend` drops warning #3; Vitest/Playwright confirms selecting candidates across two searches preserves both, opening classification while categories load keeps existing subtype, and navigating `/support/review/T1` → `T2` resets search/selection/errors.

#### `P6-B6` — `requests.js` stale route flashes, spurious `404` image requests & ESLint warning #4
- **Files:** `frontend/src/requests.js:12-20`, callers (`Tickets.jsx:96`, `Publications.jsx:36,49`, `Dashboard.jsx:29`, `TicketList.jsx:16`, `Incidents.jsx:24`, `TicketReview.jsx:17,162`)
- **Fix:** Track the exact `requestKey = `${path}|${serializedParams}`` alongside the stored result: `{ key, result, error }`.
  - Expose `result = state.key === requestKey ? state.result : null` and `refreshing = state.key === requestKey && loading` (so when `path` or `params` changes, callers immediately see `result === null` on the **very first render frame** with zero `setState` inside `useEffect` — eliminating ESLint warning #4, eliminating the wrong-ticket flash, eliminating bogus `/tickets/<new-id>/files/<old-file-id>/` `404`s, and eliminating stale Notice rows appearing under `<h1>Reports</h1>`!).
  - Wait: check **pagination/filter UX**! When only `params` change (e.g., typing in `Search` on `TicketList`), returning `result = null` shows a loading skeleton briefly (clean and prevents acting on stale rows or clicking a stale Notice row on `Reports`!). On same-key `reload()`, preserve prior `state.result` with `refreshing = true` so manual refresh stays smooth.
- **Verification:** `npm run lint --prefix frontend --max-warnings=0` passes with **0 errors and 0 warnings**! Playwright checks switching `/tickets/T1` → `/tickets/T2` emits zero `404` requests for T1's files, and switching `Notice` ↔ `Report` never displays stale rows.

#### `P6-B7` — `Publications` trapped `Archive`, missing `maxLength`, raw slugs/ISO dates, state filter & archived-draft label
- **Files:** `frontend/src/Publications.jsx:23,26,27,36,47-62,100,154,176,180,184-217`, `backend/publications/views.py:26-38,91-94`
- **Fix:**
  1. Render `Archive` directly in the editor actions whenever editing an existing non-archived publication (`item && item.state !== "Archived"`), not gated inside `{preview && ...}`.
  2. Call `mutation.clearError()` inside `<dialog onClose>` (handling `Escape`), and add `"Reload publication"` inside the archive dialog error state too.
  3. Add `maxLength` attributes matching `backend/publications/views.py:26-38` (`department`: 80, `verified_start`: 100, `root_cause`: 1000, `resolution_actions`: 2000, `preventive_steps`: 2000).
  4. In `Article`:
     - Format `report_fields.restored_at` via `formatLocalDate(...)`.
     - Map `report_fields.service` through the friendly service labels map (`live_exam` → `"Live exam system"`, etc., matching `Incidents.jsx`!).
     - Show `"Archived before publishing"` (or `"Unpublished"`) instead of `"Draft"` when `state === "Archived"` and `!published_at`.
  5. Key `<Editor>` on `${id || "new"}:${kind}:${incidentParam}` so query-param changes on `/support/publications/new` reset cleanly.
  6. Show a heading + `scrollIntoView` / focus move when clicking `"Preview publication"`.
  7. Add `published_at`/`updated_at` and `notice_type`/`department` metadata on lists where present in the payload, plus a local-timezone / future-date hint under `Expiry`.
  8. (With `P6-C11` optional ordering note) Add a **State** filter only if supported by `backend/publications/views.py` — check existing query param support before adding! If backend doesn't filter by `state`, add it cleanly as an optional allowlisted query param (`Draft`, `Published`, `Archived`) in `publications/views.py` + `docs/openapi.yaml` and sort active `Published` items above `Archived` ones (check `scripts/supplement/check_publications.py` first!).
- **Verification:** `scripts/supplement/check_publications.py` + `live.mjs:196,199` pass; Playwright confirms archiving an expired/incomplete draft without preview works, `Escape` clears dialog error, and `09b-student-report-detail-1440.png` shows `"Live exam system"` and local formatted `restored_at`.

#### `P6-B8` — `Incidents` pagination missing + detail polish
- **Files:** `frontend/src/Incidents.jsx:24-58,107,113-116,129,144,185,193,221,224`
- **Fix:**
  1. Add `Previous` / `Page N` / `Next` pagination controls backed by URL `?page=` and `has_more` (already returned by `backend/incidents/views.py:320`!). Normalize `?page=abc` with `parsePage`.
  2. Display `incident.id` in `IncidentDetail` header and `ticket.id` on each linked ticket row.
  3. Key the unlink form on `unlink` and add a `Cancel` button.
  4. Default override `<Choice name="band">` to `priority.override?.band || priority.effective_band || "Low"`; surface `"Clear override"` visibly when an override exists (not buried in collapsed `<details>`).
  5. Note `"Optional for impact-only edits"` under `Reassignment reason`, and warn when the current assigned agent is inactive.
  6. Fix grammar: `1 distinct reporter` vs `${n} distinct reporters` (**must update `frontend/tests/live.mjs:175` in the same commit!**).
  7. Pass `state={{ back: location.pathname + location.search }}` on links into `TicketDetail` and `IncidentDetail`, and render `agents.error`.
- **Verification:** Update `live.mjs:175` assertion to match `1 distinct reporter` (`exact: false` or regex `/1 distinct reporter\b/`); verify page 2 loads when `>50` incidents exist.

#### `P6-B9` — `TicketDetail` back links, workflow consistency & `Triage` inconsistencies
- **Files:** `frontend/src/Tickets.jsx:15,35-40,52,81,83,88,90`, `frontend/src/TicketWorkflow.jsx:59`, `frontend/src/Triage.jsx:28-35,48-69`
- **Fix:**
  1. In `Tickets.jsx:35-40`, sanitize `location.state?.back` (must be same-origin relative path starting with `/` and not `//`, allowlisted to known workspace routes) and default to `adminWorkspace ? "/admin/tickets" : "/tickets"` — wait: check `App.jsx` admin route for `Support tickets` (remember `/admin/tickets` is `"Support tickets"` in Admin Workspace nav, and `live.mjs:117` checks `"Back to tickets"`!). Keep visible link text `"Back to tickets"` when returning to tickets list.
  2. Hide/disable `StatusAction` when `history.error` occurs or `!history.result?.consistent`, and hide/disable `Triage` during `staleView` or `!history.result?.consistent`.
  3. In `TicketWorkflow.jsx:59`: set `aria-invalid` only for validation/note errors, not `503`/network errors.
  4. In `Tickets.jsx:15`: add `<span className="sr-only"> (opens in a new tab)</span>` on `target="_blank"` image links.
  5. In `Triage.jsx`: skip `override`/`expiry` validation when `clear` is checked; format score with `.toFixed(1)` and capitalized labels matching `Dashboard`/`Incidents`; show override expiry date; wrap override controls in `<fieldset><legend>...</legend></fieldset>`; add note that ticket triage applies while standalone or after incident resolution.
- **Verification:** `live.mjs:117` passes; verify Student/Support/Admin back links never dead-end; verify checking `clear` with blank expiry submits cleanly.

#### `P6-B10` — `RequestState` `"Try again"` missing `type="button"` & generic labels
- **Files:** `frontend/src/RequestState.jsx:4`, callers in `Dashboard.jsx:62,107`, `TicketReview.jsx:102,194,206`, `BatchWork.jsx:209`, `Tickets.jsx:52,88,90`
- **Fix:**
  1. Add `type="button"` on the `"Try again"` `<button>` in `RequestState.jsx:4`.
  2. Support optional `label` / `loadingText` prop (e.g., `"Loading history…"`, `"Try again"` kept as accessible button name where `live.mjs:67` expects `"Try again"`, using `aria-label` or surrounding heading/status text to distinguish multiple buttons on the same page). **Do not** break `getByRole("button", { name: "Try again" })` in `live.mjs:67`!
- **Verification:** `live.mjs:67` passes; verify clicking `"Try again"` inside `NewIncidentForm` or `Preview` retries the fetch instead of submitting the form.

#### `P6-B11` — `SearchField` & `Dashboard` filter race, missing `"Resolved"`, swallowed errors, `Refresh priority` feedback
- **Files:** `frontend/src/Dashboard.jsx:36-54,89-103,130`, `frontend/src/SearchField.jsx:10-16`, `frontend/src/TicketList.jsx:34,39`
- **Fix:**
  1. In `Dashboard.jsx:36-41`: use React Router's functional updater `setParams((prev) => { const next = new URLSearchParams(prev); ...; return next; })` so editing `Search` and another control within 300 ms never drops the first edit.
  2. In `SearchField.jsx:10-16`: sync `draft` when `value` changes via browser Back/Forward (`popstate` / navigation) even if the input has focus (only skip sync when the change originated from the input's own debounced commit!).
  3. Include `"Resolved"` in `Dashboard.jsx` status options **only** on `/support/tickets` (not the active-only Priority queue, or confirm backend queue endpoint filter — `frappe_extension/campus_ops/dashboard.py:94` filters out `Resolved` tickets on `queue`, so adding `"Resolved"` on `/support` queue would return 0 tickets and look broken! Instead, normalize `?state=Resolved` out on `queue` OR note `"Active items only"` and add `"Resolved"` only on `tickets`!). Add loading-phase fallback `<option>` in `Dashboard.jsx:91-95` and `Incidents.jsx:32-33` (matching `TicketList.jsx:39`).
  4. Render `catalog.error` and `agents.error` with retry controls; show `"Loading…"` instead of flashing `"Previous assignee"` while `agents.result` is `null` (`Dashboard.jsx:130`).
  5. In `Refresh priority`: display `{refreshed, remaining}` feedback (`"Refreshed N items (M remaining)."`) and guard state updates with an unmount ref. Hide `Refresh priority` on `/support/tickets` when `sort !== "priority"` (or clarify it refreshes saved priority scores).
  6. Add pagination scroll-to-top + focus heading/list ref across `Dashboard`, `TicketList`, `Publications`, `TicketReview`, and `Incidents`.
- **Verification:** Vitest tests for functional `setParams` rapid edits + Back-button sync in `SearchField`; verify `Dashboard` queue never offers a dead `"Resolved"` option while `All tickets` keeps `"Resolved"`.

#### `P6-B12` — `api.js` `FORBIDDEN` re-check & graceful session-expiry handling
- **Files:** `frontend/src/api.js:25-34`, `frontend/src/App.jsx:124-136`
- **Fix:**
  1. In `api.js:29`: when `status === 403 && code === "FORBIDDEN"` on `adminWorkspace` (only — not arbitrary non-admin `403`s), dispatch `campus-session-check` with a short cooldown (e.g. 10 s) so revoking an admin's support role triggers `/admin/api/me/` re-verification without risk of a request loop (`isMe` is already excluded).
  2. In `App.jsx:124-136`: show a brief inline session-expired banner with `"Sign in again"` link (clearing `beforeunload` warning only when the user clicks it or if already idle) instead of abruptly calling `window.location.replace(...)` over unsaved edits!
  - **Check `live.mjs`:** check whether any test expects automatic redirect to `/accounts/login/` upon session expiry (if so, preserve automatic redirect when `!dirty` and show banner when a form is dirty!).

#### `P6-B13` — `App.jsx` routing titles, 404 card & `ErrorBoundary` landmark ID
- **Files:** `frontend/src/App.jsx:20-49,84,196`, `frontend/src/ErrorBoundary.jsx:64`
- **Fix:**
  1. Add `pageTitles` entries for `*` (`"Page not found"`), `?follow_up_of=` (`"Create follow-up"`), and `/support/publications/new` (`"Create draft"`).
  2. Style the SPA 404 (`10-spa-404-1440.png`) in a clean bordered card matching `04-html-404-1440.png` with short helper text and a `>= 44px` underlined/button `"Back to tickets"` link.
  3. In `AdminNavigation`: avoid marking `"Tickets"` active on `/admin/tickets/new` if that route is requester intake (or match exact behavior cleanly).
  4. In `ErrorBoundary.jsx:64`: use `id={adminWorkspace ? "workspace-content" : "main-content"}` (matching the admin skip link target `#workspace-content`). Also check `live.mjs:55` (`document.activeElement.id === "content"` on normal portal — do **not** change the normal portal's `id="content"` in `App.jsx`!).

---

### Batch C — Backend & Frappe Polish (`P2`)

#### `P6-C1` — `failed_batches` permanently counts aborted batches
- **File:** `frappe_extension/campus_ops/dashboard.py:77`
- **Fix:** Join `tabCampus Batch b ON b.name = bi.batch` and filter `WHERE bi.outcome = 'Failed' AND b.state = 'Active'` (double-check exact column/state name `"Active"` in `frappe_extension/campus_ops/batches.py` before editing!).
- **Verification:** Run `scripts/supplement/check_batch_recovery.py` and `check_dashboard.py`; confirm aborting a failed batch drops `failed_batches` back down.

#### `P6-C2` — HTML-escaped `&amp;`/`&lt;`/`&gt;` leak into dashboard APIs, search & report `area`
- **Files:** `backend/incidents/dashboard.py:128,137-142`, `frappe_extension/campus_ops/dashboard.py:81,107,120`, `backend/publications/views.py:73-75`, `frappe_extension/campus_ops/publications.py:80`
- **Fix:**
  - Unescape `title` in `backend/incidents/dashboard.py` for `recent_incidents` and `queue` incident rows (`html.unescape`).
  - Unescape `report_fields["area"]` in `backend/publications/views.py:73-75` (leaving existing stored DB rows readable without destructive migration).
  - In `frappe_extension/campus_ops/dashboard.py:120`: escape `options["q"]` with `html.escape(q, quote=False)` when matching escaped incident titles (match `LOCATE(%(q)s, title) > 0` for tickets and `LOCATE(%(q_escaped)s, title) > 0` for incidents, or match both `(kind='ticket' AND LOCATE(%(q)s, title)>0) OR (kind='incident' AND LOCATE(%(q_escaped)s, title)>0)` so searching `"&"` matches `"Wi-Fi & VPN"` without `"amp"` false-matching incidents!).
- **Verification:** Create fictional incident `"Lab A & B"`, verify dashboard `recent_incidents`, `queue`, search for `"&"`, search for `"amp"` (no false hit), and published report `area` all behave cleanly with zero `&amp;` leakage.

#### `P6-C3` — Normalize `completed_at` to timezone-aware UTC ISO-8601
- **Files:** `frappe_extension/campus_ops/batches.py:205,211`, `backend/incidents/views.py:208`
- **Fix:** In `batches.py:205,211`, write `datetime.now(timezone.utc).isoformat()` (matching `detected_at`/`assigned_at`). In `backend/incidents/views.py:208`, wrap `incident.get("completed_at")` with `timestamp(...)` so legacy rows written before this fix also normalize cleanly.
- **Verification:** Verify `completed_at` ends with `+00:00` or `Z` and formats identically in `BatchWork.jsx:237` across timezones.

#### `P6-C4` — Dashboard SQL DST handling & negative ISO offset stripping
- **Files:** `backend/incidents/dashboard.py:99-109,121`, `frappe_extension/campus_ops/dashboard.py:15-19,100,109`
- **Fix:**
  - In `frappe_extension/campus_ops/dashboard.py:109`: handle negative offsets (`-HH:MM`) safely — better yet, store/parse `detected_at` with `REGEXP_REPLACE` or `CASE WHEN` stripping `+HH:MM`, `-HH:MM`, and `Z` only at the end (`T` position `> 10`), avoiding touching date hyphens `YYYY-MM-DD`.
  - Document clearly that `offset_seconds` assumes non-DST site zones (`UTC`, `Asia/Kolkata`); if DST zones must be supported later, use MariaDB `CONVERT_TZ(t.creation, %(site_tz)s, 'UTC')` (with fallback check that tz tables are loaded — **note:** MariaDB containers may lack loaded `mysql.time_zone_name` tables, so check before switching SQL!).

#### `P6-C5` — Degenerate TF-IDF corpus in persisted `Campus Review Decision.breakdown`
- **File:** `backend/incidents/views.py:169-183,266,339,392`
- **Fix:** Reuse the same `candidate_snapshot(client)` corpus used on `GET /matches/` when calling `review_entry(...)` on `reject`, `create_incident`, and `members` link/unlink (fetch once per request, respecting the 20 s upstream deadline). If `candidate_snapshot` is unavailable, fail safely with `503` (matching `GET /matches/`).
- **Verification:** Reject a candidate shown at `67.4 / 100` and verify the persisted `Campus Review Decision.breakdown` matches the displayed score (instead of pure-TF 1-doc score).

#### `P6-C6` — Resolved priority snapshot keeps lower active override while dropping floors
- **File:** `backend/incidents/priority.py:36-46`
- **Compatibility decision (CRITICAL):** `docs/CODEX_PROJECT_UPDATE.md:263` explicitly specifies age floors apply to *unresolved* items, and `scripts/m3/check_scoring.py:78-79` asserts `resolved["age_floor"] is None`. **Do NOT re-enable `age_floor` or `critical_floor` on `state == "Resolved"`.**
- **Fix:** Ignore unexpired overrides when finalizing `state == "Resolved"`:
  ```python
  applied = override if state != "Resolved" and override and now < override["expires_at"] else None
  ```
  (Still preserves audit history of the override in `Campus Incident Audit` / `custom_campus_triage`.)
- **Verification:** Re-run `python scripts/m3/check_scoring.py` (all 7 tests pass unchanged) and add a test confirming a `Low` override does not downgrade a resolved `live_exam` outage below its computed `base_band`.

#### `P6-C7` — `FrappeClient.ticket_files` caps raw `File` query at 100 before campus prefix filter
- **File:** `backend/core/frappe_client.py:191-200`
- **Fix:** Add `["file_name", "like", f"campus-{prefix}-%"]` (escaping `%`/`_`/`\` if any — prefix is hex/alnum, check format) directly in the Frappe query filters so non-campus Desk attachments never crowd out campus evidence images. Keep post-filtering regex verification in Python as defense-in-depth.
- **Verification:** Unit test checking the exact filter list sent by `FrappeClient.ticket_files` + existing live image probe (`scripts/supplement/check_access.py`).

#### `P6-C8` — Latent backend `500` guards & `refresh_page` accuracy
- **Files:**
  - `backend/publications/views.py:73`
  - `backend/incidents/views.py:188,209,210,243`
  - `backend/incidents/ticket_priority.py:41,57`
  - `backend/tickets/evidence.py:139`
  - `backend/config/admin.py:50`
  - `backend/incidents/dashboard.py:59,68,75-76,96`
- **Fix:**
  1. Wrap `json.loads(...)` calls on Frappe data in a small helper raising `FrappeUnavailable()` (`503`) on `(TypeError, ValueError)`.
  2. Guard `row["replayed"]` in `evidence.py:139` (`if "replayed" not in row: raise FrappeUnavailable()`).
  3. Guard `manifest.json` read in `config/admin.py:50` (`OSError`, `ValueError`, `KeyError` → raise clean `503` / `ImproperlyConfigured` log without leaking stacktrace).
  4. In `refresh_page` (`dashboard.py:59,75-76,96`): query `limit: 6` so `remaining` accurately reflects `> 5` stale items (`remaining = 1 if len(rows) > 5 else 0` or exact count from Frappe), and avoid calling `scoped_ticket` twice for the same ticket.

#### `P6-C9` — `update_incident` reason auditing & empty-incident guard
- **Files:** `backend/incidents/views.py:352-367`, `frappe_extension/campus_ops/incidents.py:191-200,219-241`
- **Fix:**
  1. Always persist `reason` (when supplied) inside `Campus Incident Audit.details` for `severity`/`urgency`/`service`/`override` edits — not only assignee changes. (Keep `reason` optional for impact-only edits to avoid breaking existing scripts like `check_workflow.py`; require `reason` only for assignee change and override set/change, matching current contract.)
  2. When unlinking the last member ticket (`prospective == []`), reject with `INVALID_STATE` or `REVIEW_CHANGED`? **Careful:** check `scripts/supplement/check_workflow.py` and `check_recovery.py` to make sure no test intentionally unlinks the last ticket! If a test does, keep allowing unlink and instead show a clear `"Link at least one ticket before starting or resolving"` warning in `Incidents.jsx`!

#### `P6-C10` — `ticket_files` POST on `Resolved` tickets & `known_status` + `sanitize_image` re-encode size
- **Files:** `backend/tickets/evidence.py:54,86-97,113,128-139,148`, `frappe_extension/campus_ops/files.py:36-80`
- **Fix:**
  1. Check `docs/Campus_Helpdesk.md` & `scripts/supplement/check_access.py`: if uploading evidence after resolution is disallowed, reject `Resolved` uploads with `INVALID_STATE` (`409`); keep existing evidence downloads working on `Resolved` tickets.
  2. Use `known_status=False` in `ticket_files` GET / `ticket_image` GET for consistency with `detail()`/`history()` (so evidence stays viewable even if an external Desk status edit occurs).
  3. In `sanitize_image`: if a valid `<= 5 MB` PNG/WebP re-encodes slightly above 5 MB, retry once with WebP lossless or PNG `optimize=True, compress_level=9` before returning `413` with an accurate message (`"Processed image exceeds 5 MB. Upload a smaller or compressed image."`).

#### `P6-C11` — Minor Frappe/auth/preview polish
- **Files:**
  - `backend/publications/views.py:91-94`: allow `Support` (via `can_read_all`) on `editor=False` to see all non-draft published notices if intended, or confirm scope in `check_publications.py` first.
  - `backend/incidents/batches.py:56-60`: return `409 INCIDENT_LOCKED` on `GET /start|resolve/` when already `Resolved` or active batch? **Wait:** `Incidents.jsx` renders `<Preview>` on active incidents — verify `BatchWork.jsx` handles `409` cleanly without showing an error on a completed incident! Only gate in `Incidents.jsx` or check `BatchWork.jsx` first.
  - `backend/accounts/forms.py:26-30`: fail closed (`503` when `settings.RATE_LIMITS=True`) vs log-and-allow? Check `scripts/test_api_limits.py` login throttle tests — failing closed on cache outage prevents brute-force bypass during Redis outages, matching `core/http.py:183-188`!
  - `frappe_extension/campus_ops/batches.py:135-137`: keep 30 s cooldown for normal running workers, and allow immediate re-enqueue if `enqueue()` recorded failure.
  - `backend/incidents/views.py:316-319` (`Incidents` pagination ordering): note clearly in API docs / UI that DB snapshot ordering is used for paging; refreshing stale priority keeps pages aligned.
  - `backend/core/health.py` / `config/urls.py`: keep `/api/health/` authenticated (no anonymous dependency probing); allow admins via `/admin/api/health/` (already wired in `admin_api_patterns`). Document clearly in `docs/openapi.yaml`.

---

### Batch D — UI/A11y Polish, OpenAPI Parity, Backup/Restore, CI & Docs (`P2`/`P3`)

#### `P6-D1` — Mobile touch targets (`>= 44 px`) across our components
- **Files:** `frontend/src/SupportTabs.jsx:21`, `backend/accounts/static/accounts/overview.css:20,35`, `backend/accounts/static/accounts/auth.css:21`, `frontend/src/Dashboard.jsx:76,78,80,86,116`, `frontend/src/Triage.jsx:55`, `frontend/src/NewTicket.jsx:352`, `frontend/src/TicketReview.jsx:218`, `frontend/src/Incidents.jsx:185`, `frontend/src/App.jsx` (404), checkboxes in `TicketReview.jsx`, `Incidents.jsx`, `Publications.jsx`
- **Fix:** Increase tab/button/nav/link hit boxes to `min-height: 44px` (with `inline-flex items-center` or generous label padding wrapping `18×18px` checkboxes so the **clickable `<label>`** is `>= 44px` tall!). Do **not** alter upstream Unfold changelist icons/checkboxes (outside our code).

#### `P6-D2` — Support Dashboard (`11-support-dashboard-390.png`, `-1440.png`) & Admin Overview (`16-admin-overview-1440.png`)
- **Files:** `frontend/src/Dashboard.jsx`, `backend/accounts/static/accounts/overview.css`, `backend/accounts/static/accounts/overview.js`
- **Fix:**
  1. Format `1048` with `.toLocaleString()` (`1,048`) to match Admin Overview.
  2. Align KPI card value baselines using flex column `justify-between` so 2-line wrapped labels (`Resolved today (IST)`) never push numbers off baseline.
  3. Remove duplicate `Incidents` / `Publications` links from the summary line beneath KPIs (already in `<SupportTabs />`), and render metadata items with `flex flex-wrap gap-x-3 gap-y-1` instead of literal middots (`·`) that leave dangling trailing dots at line wraps.
  4. Add a brief muted hint reconciling saved vs live scores (`"Queue shows saved scores; incident pages recompute live."`).
  5. Unify `"Checked ..."` timestamp format between Support Dashboard and Admin Overview; guard invalid/missing `counts.as_of` in `overview.js` against `"Invalid Date"`.
  6. On Admin Overview: show clear empty state when `activity` is empty, show sign-in prompt on `403`/expiry refresh failure, show consistent status pills alongside (or instead of mixing) priority pills on `"Recent incidents"`, and scope `overflow-wrap: anywhere` narrowly so narrow buttons/badges don't split mid-word.

#### `P6-D3` — `My tickets` mobile pill wrap (`05-student-tickets-390.png`), `Review queue`, `TicketDetail` & `Publications` visual polish
- **Files:** `frontend/src/TicketList.jsx:34`, `frontend/src/TicketReview.jsx`, `frontend/src/Tickets.jsx`, `frontend/src/styles.css:16,61,68,84,128-140`, `backend/accounts/static/accounts/theme.css`
- **Fix:**
  1. `TicketList.jsx`: stack title + meta + status badge deterministically on `<sm` (`flex-col sm:flex-row sm:items-center sm:justify-between`) so every row places the pill identically on mobile (fixing the lone `"Other report 1798665950555"` outlier). Switch flex filter bar to a responsive CSS grid matching `Dashboard.jsx`.
  2. `TicketReview.jsx`: align `• Open` pill consistently on the right on desktop and add `min-w-0 break-words` where missing (`Incidents.jsx:46,185`, `TicketReview.jsx:26,218`, `BatchWork.jsx:216`).
  3. `Tickets.jsx`: add subtle `border border-[var(--campus-border)]` around evidence thumbnail frames (so white PNGs don't vanish into the white card), and span `Category` / `Subtype` / `Requester email` cleanly (e.g., 3-col on desktop or full-row email on 2-col).
  4. `styles.css`: restrict `:hover` to `:not(:disabled)`; align `<h1>` weight/tracking with `overview.css`; add `max-height: 85dvh; overflow-y: auto; padding: 1.5rem; border-radius: 0.75rem;` specifically on `#root dialog.campus-dialog` (higher specificity than Unfold's unlayered `dialog` rule!).
  5. `theme.css`: add `[data-tone="neutral"]` explicit token rule so nested neutral badges never inherit an ancestor's tone colors.

#### `P6-D4` — `NewTicket` & `Signup` inline validation + `<fieldset>` + `<select>` polish (`02b`, `07b`)
- **Files:** `frontend/src/NewTicket.jsx`, `backend/templates/registration/signup.html`, `backend/templates/registration/login.html`, `backend/accounts/static/accounts/auth.css`, `backend/templates/errors/500.html`
- **Fix:**
  1. Add `noValidate` on `NewTicket` and `Signup` forms **paired with** full inline field error messages (matching server errors, no browser orange popup colliding with red border + blue focus ring!). On `Signup`, preserve server-side Django validation as source of truth and add simple client-side empty-field inline messages or render server errors cleanly on submit (test with Playwright that submitting blank fields shows clear inline errors with `aria-invalid` and focus moved to the first invalid field!).
  2. Replace bordered `<fieldset><legend>` line-break styling on `Image attachments (optional)` with a clean `<div>` card header (`role="group" aria-labelledby="..."`).
  3. In `auth.css`: set `background-color: #fff` + consistent border/padding on `select` so `Campus role` matches `<input>` boxes.
  4. In `signup.html` / `login.html`: render `<div role="alert">` only when `form.errors` / `messages` is non-empty; move inline signup help-text style into `auth.css`; style Django `messages` by tag (`error`/`warning`/`success`) instead of always green `.success` with `✓`.
  5. In `500.html:5`: add `overflow-wrap: anywhere` / `word-break: break-all` on `<code>{{ request_id }}</code>` for `320px` viewports.

#### `P6-D5` — Admin changelist/form chrome & Unfold template overrides
- **Files:** `backend/accounts/static/accounts/unfold-theme.css:15-17`, `backend/accounts/models.py:66` (+ new `0007` `AlterModelOptions` migration), `backend/templates/unfold/helpers/shortcuts.html:45-54,114,116`, `backend/templates/unfold/helpers/command.html:41`, `backend/templates/unfold/helpers/welcomemsg.html:19,23`
- **Fix:**
  1. Fix focus specificity in `unfold-theme.css`: change `#id_is_active:not(:checked)` to `#id_is_active:not(:checked):not(:focus-visible)` (or move focus ring to `#id_is_active:focus-visible` with higher specificity) so keyboard focus stays a `3px` blue ring.
  2. Change `CampusEnrollment.Meta.verbose_name_plural` from `"campus roster"` → `"campus roster entries"` and generate the metadata-only Django migration (`0007_alter_campusenrollment_options.py` — zero DDL change on MariaDB). Verify `"4 campus roster entries"` on `/admin/accounts/campusenrollment/`.
  3. Fix `shortcuts.html`: remove the dead `"Toggle dark/light mode"` (`Ctrl+E`/`Cmd+E`) row while `THEME="light"` is locked, and fix the concatenated ligature typos (`:114,116`).
  4. Fix `command.html:41`: turn the close `<span>` into `<button type="button" aria-label="Close">`.
  5. Fix `welcomemsg.html:19,23`: use `truncate` instead of abrupt `overflow-hidden whitespace-nowrap` clipping.
  6. Add a concise top `"← Admin overview"` link on non-overview admin templates if cleanly achievable via a single Unfold header override without duplicating navbars (check `21-admin-users`, `22-admin-roster`, `23-admin-groups`, `24-admin-pw-change`, `25-admin-user-add`).

#### `P6-D6` — `docs/openapi.yaml` response-schema parity & stronger parity test
- **Files:** `docs/openapi.yaml:1359-1366,1384-1398,1510-1519,1611-1619,1735-1742,1783-1796`, `scripts/test_openapi_parity.py`
- **Fix:**
  - `TicketDetail`: remove `modified_at` from `required` (omitted for non-`can_read_all`), change `revision` `minimum: 0`, add `can_follow_up: {type: boolean}` (from `P6-B3`).
  - `IncidentListResponse`: add `page`.
  - `ReviewQueuePage`: add `page` and `truncated`.
  - `MatchListResponse`: add `version` and `provisional`.
  - `CategoryItem`: add `key`, `type_id`, `subtype_keys`.
  - `PublicationItem`: explicitly define `report_fields` properties.
  - Extend `scripts/test_openapi_parity.py` to also assert key presence on mocked/serializer-level sample dicts for those 6 schemas so response drift fails CI.

#### `P6-D7` — Hardcoded port `8080` in `scripts/m2/check_live.py` & `README.md` portability
- **Files:** `scripts/m2/check_live.py:147`, `README.md:252`
- **Fix:**
  1. Replace `HTTPConnection("127.0.0.1", 8080, timeout=5)` with `parsed = urlsplit(ORIGIN); HTTPConnection(parsed.hostname or "127.0.0.1", parsed.port or (443 if parsed.scheme == "https" else 80), timeout=5)` (or `HTTPSConnection` if `parsed.scheme == "https"`).
  2. Update `README.md:252` to explicitly distinguish the 3 pure-HTTP `CAMPUS_TEST_ORIGIN` scripts (`check_dashboard.py`, `check_publications.py`, `seed_demo.py`) from the 8 scripts that require the local native bench/runtime directory and `127.0.0.1:8082`.

#### `P6-D8` — Backup / restore script coverage & hygiene
- **Files:** `scripts/supplement/backup_compose.sh:15-45`, `scripts/supplement/check_restore_compose.sh:25-26,49-102`, `scripts/supplement/check_restore.sh:17,40-60`
- **Fix:**
  1. `backup_compose.sh`: add host-side `EXIT`/`ERR` `trap` cleaning incomplete `$dest` on failure, and also archive `frappe-integration` volume (`m0.env`/`timezone`) into the encrypted/private `0700` backup dir (without logging contents; warn operators to store `.env` separately).
  2. `check_restore_compose.sh`: assert `checked_files > 0` (matching `check_restore.sh:59`) when files exist (or parameterize `--expect-files`), validate row counts/readability for `tabCampus Incident`, `tabCampus Incident Audit`, `tabCampus Review Decision`, `tabCampus Batch`, `tabCampus Batch Item`, `tabCampus Publication`, full contiguous `Campus Ticket Event` `sequence`/`from_status` chain, and `public-files.tar` extraction. Keep the MariaDB readiness wait robust with explicit timeout diagnostics.
  3. `check_restore.sh`: add `trap 'rm -rf "$work"' EXIT` (leaving cleanup opt-out via `KEEP_RESTORE_WORK=1` for debugging).
  4. Document `scripts/supplement/backup.sh`'s `LD_LIBRARY_PATH` coupling to Debian MariaDB libs + host `/usr/bin/mysqldump` (and check whether `mariadb-dump` is available or if `backup.sh` should clear/scope `LD_LIBRARY_PATH` only around `mysqld` calls, **not** around host `mysqldump` — test before changing!).

#### `P6-D9` — `.github/workflows/checks.yml`, `deploy/Caddyfile`, `seed_demo_accounts.py` & `requests` pin
- **Files:** `.github/workflows/checks.yml:20-43,65-116`, `deploy/Caddyfile:10,24-27`, `backend/accounts/management/commands/seed_demo_accounts.py:33`, `scripts/m0/django.txt:7`
- **Fix:**
  1. `checks.yml`: upgrade `pip` (`python -m pip install --upgrade pip`) before `pip-audit --local --ignore-vuln CVE-2026-137940` (prevents `PYSEC-2026-3721` runner drift); pin `ruff` and `pip-audit` versions; set `DJANGO_SECRET_KEY` on `unittest discover -s scripts -v`; add `caddy validate --config deploy/Caddyfile` (via `caddy:2.10-alpine` container) and `docker/build-push-action` build check for `scripts/bench.Dockerfile` (cache-friendly or validate step); deduplicate `scripts/*.sh scripts/**/*.sh` glob; add `DJANGO_TRUSTED_PROXIES` / verify `REDIS_RATE_PASSWORD` works without `CAMPUS_RATE_CACHE` (matching `P6-A6`).
  2. `deploy/Caddyfile`: raise `/admin/` non-upload POST `max_size` (e.g. `1048576` = 1 MB for Django Admin user/group forms, keeping `131072` on `/api/` JSON writes!) — check `max_size` matcher carefully so `/api/` and `/admin/api/` stay strictly `131072` (except upload regex `5308416`)! For HSTS, interpolate `{$DJANGO_HSTS_SECONDS:31536000}` (passing `DJANGO_HSTS_SECONDS` into `edge` environment in `compose.staging.yaml`).
  3. `seed_demo_accounts.py:33`: read `config("CAMPUS_BIND_IP", "127.0.0.1")` (from `config.settings` or `settings.ALLOWED_HOSTS` check) so `.env`-only `CAMPUS_BIND_IP` triggers the non-loopback `--simple-passwords` warning.
  4. Align `requests` note between `scripts/m0/django.txt` (`2.34.2`) and `scripts/m0/requirements.txt` (`2.33.1`) only if compatible with Frappe 16.68.0 (otherwise leave `requirements.txt` untouched and document separate venvs!).

#### `P6-D10` — Stale documentation cleanup
- **Files:** `AI_USAGE.md:13`, `docs/LIVE_PROGRESS.md:29`, `docs/PROGRESS.md:6-14,639,668`, `README.md`
- **Fix:**
  1. `AI_USAGE.md:13`: update `"Six scoring tests passed"` → `"Seven scoring tests passed"` (preserving the historical research example).
  2. `docs/LIVE_PROGRESS.md:29` and `docs/PROGRESS.md:6-14,639,668`: update stale status lines (`M0`, `M6`, Phase 5 already committed & pushed at `a345b3c`, plus record Phase 6 commit/verification once executed).
  3. Keep `.env.example` synchronized with every config change in Batch A/D.

---

## 4. Compatibility & Non-Breakage Matrix (Checked Against Project)

| Planned Fix | Checked Against | Potential Breakage Risk Found | Mitigation Built Into Plan |
| --- | --- | --- | --- |
| `P6-A1` (`CampusAdminLoginForm` → `unfold.forms.AuthenticationForm`) | `backend/config/admin.py:19-21` lazy property (`AppRegistryNotReady` fix), `unfold/forms.py:95-104` | Eager import triggers `AppRegistryNotReady`; global `SITE_URL` change would break logged-in admin `"View site"` | Keep lazy `login_form` import; override **only** `unauthenticated_header.html`, never `admin.site.site_url` / `UNFOLD["SITE_URL"]` |
| `P6-A2` (Chunked `413` middleware fix) | `settings.py:41` (`DATA_UPLOAD_MAX_MEMORY_SIZE = 256 KB`), `test_api_limits.py:71-85`, `BaseHandler._get_response` | **Calling `request.body` on `image_upload` would break valid 256 KB–5 MB chunked image uploads with `RequestDataTooBig`!** Also `process_exception` does not catch `CsrfViewMiddleware.process_view` exceptions | Drain `request.body` **only** when `not image_upload`; for `image_upload`, use `process_exception` + `api_error` + verify with `Client(enforce_csrf_checks=True)` (and if headerless chunked upload hits `CsrfViewMiddleware`, cap via `bounded.read()` before CSRF runs) |
| `P6-A3` (`classify_ticket` / `ticket_priority` locks) | `tickets.py:150-158`, `batches.py:43-58` | Locking `Ticket` then `Incident` deadlocks against `batches.py` (locks `Incident` then `Ticket`) | Lock `Incident` **first**, then `Ticket`, then re-verify link — exact same order as `tickets.py:150-158` |
| `P6-A4` (`FRAPPE_TIME_ZONE` fallback) | CI `manage.py check`, UTC Frappe sites, `compose*.yaml` | Hardcoding `Asia/Kolkata` would break UTC sites and CI | Read explicit env var first, then sibling `timezone` file next to `FRAPPE_CREDENTIAL_FILE`, else fall back to `"UTC"` with warning |
| `P6-A5` (`DJANGO_TRUSTED_PROXIES`) | `checks.yml:69-89`, Podman Compose, `compose.yaml` | `0.0.0.0/0` allows header spoofing; `:?` breaks CI; hardcoded subnet CIDR collides in Podman; trusting all RFC 1918 lets `web`/`worker`/`db` spoof `X-Real-IP` | Add un-subnetted `edge-net` connecting only `edge` and `django`, keep `django` with zero host ports, document exact split-host override |
| `P6-A6` (`REDIS_RATE_PASSWORD` + `bootstrap.sh`) | `compose.yaml` (no password), special chars in passwords | Raw `${REDIS_RATE_PASSWORD}` in URL breaks passwords containing `@`, `:`, `/`, `#`, `%` | URL-encode with Python `urllib.parse.quote(..., safe="")` inside startup shell; preserve existing `common_site_config.json` keys |
| `P6-B3` (`can_follow_up` flag) | `backend/tickets/views.py:25`, `live.mjs:207`, `docs/openapi.yaml` | Leaking `owner` UUID would violate privacy rule; removing link from student's own resolved ticket breaks `live.mjs:207` | Compute boolean server-side only; never return `owner` UUID; update `openapi.yaml`; verify `live.mjs:207` still sees link for owner |
| `P6-B4` (`ImagePreview` ESLint fix) | React 19 StrictMode double-effect | Creating URL in `useMemo` + revoking in `useEffect` breaks previews in StrictMode dev mode | Create/revoke object URLs in add/remove event handlers + unmount ref cleanup instead of `useMemo`+`useEffect` |
| `P6-B6` (`requests.js` stale flash fix) | All callers expecting `{ result, error, loading, reload }` | Changing return shape breaks callers; showing stale rows during reload vs clearing on param change | Keep return shape backwards-compatible; key state on `path|params` so route/param changes immediately expose `result = null` on render frame 1 |
| `P6-B8` (`1 distinct reporter` grammar) | **`frontend/tests/live.mjs:175`** | **Exact existing assertion `getByText("1 distinct reporters", { exact: false })` WILL FAIL** if only `Incidents.jsx` is edited | Update `frontend/tests/live.mjs:175` in the exact same commit as `Incidents.jsx` |
| `P6-B10` (`RequestState` `"Try again"`) | **`frontend/tests/live.mjs:67`** | Changing visible button text from `"Try again"` breaks `getByRole("button", { name: "Try again" })` | Keep visible button label `"Try again"`; add `type="button"` and surrounding section context / `aria-describedby` |
| `P6-B11` (`Dashboard` `"Resolved"` status) | `frappe_extension/campus_ops/dashboard.py:94` | Adding `"Resolved"` to Priority queue `<select>` always returns 0 rows because SQL excludes `Resolved` on `queue` | Offer `"Resolved"` only on `/support/tickets`, not on active-only Priority queue |
| `P6-B12` (`api.js` `FORBIDDEN` re-check) | `config/urls.py:31-48`, `api.js:26` | Re-checking on every `403` can trigger repeated `/me/` calls or redirect loops on CSRF/permission denials | Scope to `adminWorkspace` + `code === "FORBIDDEN"` (never `CSRF_FAILED`) with cooldown; `isMe` stays excluded |
| `P6-B13` (`ErrorBoundary` landmark ID) | `frontend/tests/live.mjs:55` | Renaming normal portal's `id="content"` breaks `skipLink` focus assertion | Leave `App.jsx` portal `id="content"` untouched; fix only `ErrorBoundary.jsx` fallback landmark ID |
| `P6-C6` (`Resolved` priority rule) | **`scripts/m3/check_scoring.py:78-79`**, `docs/CODEX_PROJECT_UPDATE.md:263` | **Re-enabling `age_floor`/`critical_floor` on `Resolved` breaks `check_scoring.py` and violates spec** | Keep `age_floor = None` and `critical_floor = None` on `Resolved`; drop only unexpired `override` on `Resolved` |
| `P6-C9` (empty incident unlink) | `scripts/supplement/check_workflow.py`, `check_recovery.py` | Blocking last-ticket unlink could break an existing recovery test | Check tests before blocking; if exercised, keep unlink allowed and surface clear UI warning |
| `P6-D5` (`verbose_name_plural = "campus roster entries"`) | `backend/accounts/migrations/0006_verified_campus_roster.py`, CI `makemigrations --check` | Changing model `Meta` without generating a migration **fails CI `makemigrations --check --dry-run`** | Commit generated `0007_alter_campusenrollment_options.py` alongside `models.py` (metadata-only, zero MariaDB DDL) |
| `P6-D8` (`backup.sh` `LD_LIBRARY_PATH`) | Host Oracle MySQL `9.7.4` `mysqldump` vs `.venv/m0/db` MariaDB `11.8` libs | Removing `LD_LIBRARY_PATH` blindly might break `mysqld` binaries under `.venv/m0/db` | Only un-scope `LD_LIBRARY_PATH` around host `/usr/bin/mysqldump` (and verify on a test dump) |
| `P6-D9` (`Caddyfile` body cap) | `deploy/Caddyfile:20-27`, `JSON_REQUEST_LIMIT` | Raising `@non_uploads` broadly would weaken the `128 KB` API JSON cap | Use separate `@admin_forms` matcher (`path /admin /admin/*` AND `not path /admin/api/*`), keeping API non-uploads strictly `131072` |
| `P6-D9` (`scripts/m0/requirements.txt`) | Frappe `16.68.0` pinned dependencies | Bumping `requests` in `requirements.txt` could break Frappe upstream pins | Leave `requirements.txt` pinned; keep separate venvs documented |

---

## 5. Intentionally Out of Scope (Do NOT "Fix")

- **Upstream Unfold quirks** (no upstream edits allowed per `AGENTS.md`):
  - `Permissions policy violation: unload` console errors on Unfold changelists/add pages.
  - `axe` moderate `region` findings on Unfold `.mb-4`/`.z-40` headers and `.absolute` login wrapper.
  - Unfold changelist `small24` header/sort/checkbox sizes (`16–20px`), `Filters` `<a href="#">` Alpine.js toggle, sticky pagination bar in Chromium full-page screenshots, `+` button appearing on `/admin/accounts/user/add/`, and Django's `"Single Sign-On or LDAP"` `usable_password` help text.
  - Plain text `Support`/`Student` vs purple `Admin` badge (optional aesthetic preference, not a bug).
- **False positives verified clean in audit:**
  - `truncatedTexts: "Skip to content"` (`cw: 0` is the `1px` `clip-path` screen-reader skip link).
  - `rawIcons: True` on `/admin/password_change/` (zero Material Symbols icons on that page).
- **Deferred external/environment items (carry forward as known caveats):**
  - `Pillow==13.0.0` `CVE-2026-137940` temporary ignore in `checks.yml` (remove once Pillow `13.1.0` ships on PyPI).
  - Local `.venv` `pip==26.1.2` `PYSEC-2026-3721` (container image already upgraded; CI fix included in `P6-D9`).
  - Firefox/WebKit Playwright cross-browser runs (not installed locally).
  - Full combined single-stack `compose.staging.yaml` `up -d` including Frappe `web`/`worker`/`scheduler` beside `db`/`migrate`/`django`/`redis-rate`/`edge`.
  - Historical `campus-helpdesk-demo.service` (`runtime-m1`) inactive state and synthetic owner UUID on `runtime-fix-verify` ticket `0748`.

---

## 6. Verification Gate After Each Batch

Run after **every** batch (scoped + full regression before pushing Phase 6):

1. **Offline frontend & lint:**
   ```zsh
   npm run lint --prefix frontend -- --max-warnings=0
   npm test --prefix frontend
   npm run build --prefix frontend
   ```
2. **Offline backend, migrations, OpenAPI & shell:**
   ```zsh
   DJANGO_SECRET_KEY=ci-only-check .venv/bin/python backend/manage.py check
   DJANGO_SECRET_KEY=ci-only-check .venv/bin/python backend/manage.py makemigrations --check --dry-run
   DJANGO_SECRET_KEY=ci-only-check .venv/bin/python -m unittest discover -s scripts -v
   .venv/bin/python scripts/m3/check_scoring.py
   .venv/bin/openapi-spec-validator docs/openapi.yaml
   .venv/bin/ruff check --select E7,E9,F backend frappe_extension scripts
   bash -c 'shopt -s globstar && for f in scripts/*.sh scripts/**/*.sh; do bash -n "$f"; done'
   ```
3. **Containers & Caddy (after Batch A & Batch D):**
   - `podman compose --env-file <tmp_env> -f compose.yaml config -q`
   - `podman compose --env-file <tmp_env> -f compose.yaml -f compose.staging.yaml config -q`
   - `caddy validate --config deploy/Caddyfile`
   - Staging smoke test with `REDIS_RATE_PASSWORD` containing `@:%#` and **no** `CAMPUS_RATE_CACHE`.
4. **Live suite + fresh screenshot re-check (after Batch B/C/D):**
   - All live checks (`m1`, `m2`, `m3`, `supplement/*`, `frontend/tests/live.mjs`).
   - Re-capture screenshots specifically verifying:
     - `03-admin-login-1440.png` (visible Email/Password borders + `"Return to sign in"` flow)
     - `02b-signup-errors-1440.png` & `07b-new-ticket-validation-other-1440.png` (inline validation, no native popup, clean attachments group, white `<select>`)
     - `05-student-tickets-390.png` (consistent pill wrap)
     - `09b-student-report-detail-1440.png` (`"Live exam system"`, local formatted `restored_at`)
     - `10-spa-404-1440.png` (card + `>=44px` link + `<title>`)
     - `11-support-dashboard-390.png` (`1,048`, aligned baseline, no duplicate links or dangling middots)
     - `12-support-tickets-1440.png` & `17-admin-tickets-1440.png` (`Opened` and `Evaluated` agree without `+05:30` shift)
     - `14b-support-incident-detail-1440.png` (`1 distinct reporter`, IDs visible)
     - `22-admin-roster-1440.png` (`4 campus roster entries`)
     - `15-support-publications-1440.png` (state filter & `Archive` un-gated)
     - `21-admin-users-1440.png` & `/admin/accounts/user/<id>/change/` (`#id_is_active` blue focus ring when unchecked)
