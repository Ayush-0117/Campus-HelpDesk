# Campus Helpdesk live progress

30 December 2026, 01:38 IST. The Admin namespace and seven-day resolution chart are live at http://127.0.0.1:8080/admin/. Admin Tickets and private assets use protected Admin APIs. Existing requester and Support workflows passed in desktop Chrome and iPhone 13 WebKit emulation. See [PROGRESS.md](PROGRESS.md#admin-workspace-namespace-and-activity-chart).

The regular Support sidebar now omits the Administration entry. Verified in Chrome with both demo roles. The Admin workspace remains at /admin/.

The regular sidebar now contains My tickets, Notices, Reports and Report an issue with Unfold icons. Verified on the live Support dashboard in Chrome.

Campus Admin accounts now redirect from the regular portal to /admin/ and receive HTTP 403 from the regular APIs. Live Chrome checks passed for Admin, Support, Student and Staff.

30 December 2026 IST. Production-readiness review completed. The current frontend builds, 12 offline tests passed, and live Student, Support and Admin read checks passed in Chrome. The disposable write regression was blocked during startup. The checked-in setup remains a local reviewer demo. [Findings and verification](PRODUCTION_READINESS.md)

30 December 2026 IST. Both portals build to compiled assets. The full browser workflow passed in Chrome, Firefox and WebKit on the disposable Frappe site. Live API checks verified private recovery, CSRF and ownership, as well as Frappe rollback, replay and outage behavior. The regular demo continues on its existing loopback runtime. [Hardening and verification](PROGRESS.md#frontend-api-and-private-staging-hardening)

The compiled build also passed Pixel 7, desktop Safari and iPad profiles, completing the six-profile matrix. The private TLS edge smoke passed, and the fresh 300-ticket worker interruption recovered all outcomes with three ordered events per ticket.

30 December 2026 IST. The live [Admin workspace](http://127.0.0.1:8080/admin/) shares the same header, menu and content frame across Overview, Tickets, Duplicates, Incidents, Notices and Reports. Verified on the regular demo at 1440 px and 390 px. [Verification](PROGRESS.md#shared-admin-workspace-layout)

30 December 2026 IST. The live [Admin panel](http://127.0.0.1:8080/admin/) has no left sidebar. Workspace links sit above the content. The account, Change password and Sign out are in the footer. Verified on the regular demo in desktop and narrow Chrome and in the disposable compiled Chrome and iPhone WebKit workflow. [Verification](PROGRESS.md#admin-navigation-and-account-footer)

30 December 2026 IST. Phase 0 items P0-01 through P0-05 are complete. On `runtime-fix-verify`, the reviewer fixture ran twice with four stable ticket IDs, seven ordered events and two notices. Chrome verified both first pages. The authorized `runtime-m1` backup restored independently and verified 58 owned histories and 13 private file links. The new `runtime-demo-clean` site was seeded separately and stopped after provisioning. The existing regular demo remains active. [Verification](PROGRESS.md#p0-05-disposable-seed-rehearsal-r06-doc-01-ops-01-u04-u12)

30 December 2026 IST. The P0-06 pre-commit regression passed on `runtime-fix-verify`, including Chrome, Frappe rollback and outage, requester isolation, and interrupted batch recovery. Git staging, commit, push and clean-clone verification await authorization. [Verification](PROGRESS.md#p0-06-baseline-review-before-git-approval-r06-doc-01-doc-03-u12)

30 December 2026 IST. The Phase 0 baseline was pushed at `1744bf3` and passed the native clean-clone rehearsal. A fresh disposable Frappe and Django stack passed seed replay, Chrome, rollback, outage and supplemental workflow tests. The regular demo remains active. Phase 1 is paused for Ayush's approval. [Verification](PROGRESS.md#p0-06-and-phase-0-exit-r06-doc-03-t10-u12)

30 December 2026 IST. Phase 1 (`P1-01` through `P1-11`) passed an adversarial diff audit and follow-up fixes on `runtime-fix-verify` and `runtime-enrollment-verify` and was committed/pushed at `d034df6`. All offline checks, live suites, `check_batch_recovery.py`, `check_enrollment.py`, `npm run test:browser --prefix frontend` (`chromium 159.0.8154.112`), and forced Frappe outage passed. [Verification](PROGRESS.md#phase-1-remediation-exit-p1-01-through-p1-11--r01r05-e01e06)

31 December 2026 IST. Phase 4 (`P4-01`–`P4-05`, API security hardening, Django/`FrappeClient`, Caddy CSP/caps, and OpenAPI 3.1 parity) plus a combined Phase 0–4 test pass and second-pass bug audit are complete on top of `c423909` (uncommitted pending review). Five bugs caught in the second pass were fixed and re-verified (`RECHECK_GATE_ALL_OK`): empty-password login lockout bypass, Admin Overview `320/390 px` chart tooltip overflow, `POST .../files/<file_id>/` cap + dual-header chunked guard, branded HTML `429` for auth throttling, and non-list Frappe envelope + case-insensitive roster warning checks. Verified: `25/25` offline tests, `7/7` scoring tests, `manage.py check`, staging `check --deploy` (only `W005`/`W021`), `COMPOSE_STAGING_CONFIG_OK`, `CADDY_VALIDATE_OK`, `CADDY_LIVE_ALL_OK`, all 19 combined live suites on `runtime-fix-verify` (incl. `0` enforced portal CSP violations and `0` non-Alpine Admin `Report-Only` CSP violations across 15 routes), `check_enrollment.py` on `runtime-enrollment-verify`, `check_tooltip_overflow.mjs` (`320/390 px`), `p3_verify_ui.mjs` (`0` overflows across 20 screens), `p4_recheck_probe.py`, `p4_live_probe.py`, and `django.log` secret scan. Phase 4 awaits Ayush's approval before commit/push or Phase 5 (`P5-01`–`P5-05`). [Verification](PROGRESS.md#combined-phase-04-verification-and-second-pass-bug-fixes)
