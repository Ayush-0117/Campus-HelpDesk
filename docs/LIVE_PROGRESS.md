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

30 December 2026 IST. Combined Phase 1 + Phase 2 cross-phase audit (`ab6fbff..working tree`) caught and fixed 4 more bugs on top of `d034df6` (uncommitted pending review): critical abort-`resolve` `Urgent`/age floor loss (deferred `batch.final_priority` until `finalize()`), unnecessary `refresh_page()` snapshot scans, missing `active_batch` lock in `classify_ticket()`, and dangling ISO offset handling in `campus_ops/dashboard.py`. All 15 live suites (including `p1_p2_cross_probe.py`, Chrome E2E, and forced Frappe outage) passed (`COMBINED_P1_P2_GATE_OK`); `campus-helpdesk-demo.service` remains active and untouched. Phase 3 awaits Ayush's approval. [Verification](PROGRESS.md#phase-2-remediation-exit-p2-01-through-p2-03)
