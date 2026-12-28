# AI usage

This record presents two examples for the review and retains earlier implementation evidence below.

## 1. Programming task — priority overrides and age floors

**Representative prompt.** Ayush asked Codex to “Implement and verify all missing or partially implemented features and backend logic in dependency order” under the supplemental specification. Codex found that a time-limited Support override could put an aged ticket or incident below its age floor and asked Ayush which policy to apply.

**Candidate decision.** Ayush replied, “Protect the 48-hour Medium and 96-hour High floors as well as blocked live exams.” Codex implemented that policy in the shared scorer used by standalone tickets and incidents. An active Low override can lower a score only as far as the applicable floor.

**Verification.** Six scoring tests passed, including active Low overrides at exactly 48 and 96 hours and the blocked live-exam rule. A live Frappe check independently read the audit event after an override expired and Support refreshed the saved priority. [Shared scorer](backend/incidents/priority.py) · [Scoring tests](scripts/m3/check_scoring.py) · [Live workflow](scripts/supplement/check_workflow.py)

## Earlier programming evidence — M0 private integration check

**27 December 2026, Codex.** Prompt excerpt: “Implement and verify the milestone step by step. Maintain documentation and update docs/PROGRESS.md. Do not proceed to M1 until M0 has been verified.”

The first [Python probe](scripts/smoke.py) authenticated, but HD Ticket creation returned 403. Codex traced the failure to a second save in Helpdesk’s communication hook. The upstream customer path also replaces the submitted requester with the session email. Codex replaced the create-only account with a dedicated [Helpdesk Agent](scripts/provision_m0.py), checked that it lacked manager and ticket deletion rights, and kept credentials server-side. This role can still see other tickets, so Django must enforce ownership.

**Verification.** `bash scripts/m0/run.sh` created ticket 0002, verified Open, type and email by ID, then confirmed anonymous HTTP 403 and reuse after restart. All five [client tests](scripts/test_smoke.py) passed. See [progress](docs/PROGRESS.md). Candidate assessment of this implementation is pending.

**Independent review · 27 December 2026, Codex.** Ayush asked to “independently verify the previous implementation and test results” and to wait for approval before M1. The original runner could pass by reading an existing seed, and a live worker process alone did not prove a queued job could run. Codex kept the saved site and credentials, tested creation in a fresh disposable site with the existing dependencies, and added a queued site read to the runner. The review also tightened the saved-description comparison and checked that an enabled SLA could not silently override the Open default. The fresh site created a ticket, reused its ID after restart and returned 403 to a guest. Six offline tests passed. Ayush's assessment of these changes remains pending. [M0 runner](scripts/m0/run.sh) · [verification record](docs/PROGRESS.md)

**M1 follow-up · 27 December 2026, Codex.** Ayush approved moving past the M0 review. The first live M1 login failed with 403 because Vite's shorthand proxy rewrote the Host header to Django's port. Codex verified the proxy behavior in the installed Vite code and set the proxy to preserve the original host. Django then accepted the same-origin login and still rejected a login without a CSRF token. Independent requester sessions, a concurrent identical submission, and a real Chrome workflow passed. This is a recorded implementation decision by Codex. Ayush's personal assessment of the M1 result remains pending. [Proxy configuration](frontend/vite.config.js) · [HTTP acceptance checks](scripts/m1/check_live.py) · [Chrome acceptance check](frontend/tests/live.mjs)

## 2. Non-programming task — research, architecture and development planning

**Date and tool:** 27 December 2026; ChatGPT.

**Task:** Before coding the Software Developer Internship Assignment 2026–27, I used AI to review the requirements, identify design risks and convert the selected ideas into a fixed, dependency-ordered development specification. My aim was to reduce avoidable design changes, repeated context explanations to coding models and implementation rework within my four-day internal schedule (three coding days and one delivery day).

**Representative prompts (excerpts from the conversation):**

> I want you to find a way to resolve these issues without increasing the overall development time.

This referred to twelve outstanding architectural decisions, AD-01 through AD-12, including authentication, ownership, lifecycle, idempotency, audit, recovery, testing and reproducibility.

> Now, compile all the ideas into a comprehensive and detailed project synopsis. Include the system architecture, backend logic architecture, frontend design (a smooth, monochrome interface inspired by ChatGPT's light mode), data flow diagrams, database architecture, and any additional specifications that can make the development process well-defined, consistent, and predictable.

**Output and my judgment:** I accepted the framework-first architecture, centralized business rules, reusable modules and milestone gates. I chose Django rather than FastAPI and MariaDB rather than SQLite. I rejected simplifying duplicate detection and dynamic priority calculation merely to meet the deadline. Instead, I selected user-provided categories, dropped the social feed/upvote concept because popularity and free-riding could distort reporting, and reduced frontend polish and analytics. This changed the proposed design: backend complexity was retained where it mattered, while unnecessary product features and parallel infrastructure were removed. I required a complete specification and permanent instructions for Codex before implementation began.

**Verification:** During planning, we compared the design with the assignment's required React → Python → Frappe path, Frappe ownership of tickets and history, category mapping, exact ticket lifecycle, nonblank resolution note and delivery requirements. We separated mandatory requirements from selected enhancements, documented the twelve architectural decisions, and defined milestone exit tests (R01–R06, T01–T10, M0–M6). The generated synopsis, build plan and agent instructions were reviewed for these constraints and the four-day schedule. This is a design-level review, not a running integration test or employer approval. Dependency compatibility, actual runtime behavior, scoring quality and the fresh-clone procedure remain to be verified. The design is intended to reduce rework; no measured time savings are claimed.

**Evidence:** [Assignment summary](docs/ASSIGNMENT.md); [synopsis](docs/Campus_Helpdesk.md), sections 2–4, 8–15, 22–27; [milestones](docs/BUILD.md); [agent constraints](AGENTS.md); [research decision record](docs/RESEARCH_LOG.md); [progress](docs/PROGRESS.md). The source conversation is the actual AI interaction; preserve these excerpts and redact secrets from later evidence.

**Local demo follow-up · 28 December 2026, Codex.** Ayush requested simpler demo passwords. Codex made the shared password an explicit option used by the native launcher and preserved the role and prior-password checks for existing demo accounts. The new credentials were applied to the running stack and verified with the Chrome sign-in workflow.

**Report workflow follow-up · 28 December 2026, Codex.** Ayush reviewed the minimal form and requested more report context, image attachments, expanded categories and subtypes, and a custom category name under Other. Codex stored the custom name separately from the native category so filtering remained consistent, and used the existing Django and Frappe path for private images with independent retries. Verified the resulting flow in Chrome and through the live HTTP checks. [Form](frontend/src/NewTicket.jsx) · [private image endpoints](backend/tickets/evidence.py) · [verification](docs/PROGRESS.md)

**Status workflow follow-up · 28 December 2026, Codex.** Ayush approved moving on to M2 after reviewing the reporting changes. Codex placed the status and event writes in a single Frappe request, checked event replay under the same row lock, and tested a failed event insert after the ticket save. A separate HTTP read still showed revision 2 and no resolution event. The retry succeeded, and a two-worker race produced only one new event. [Workflow](frappe_extension/campus_ops/tickets.py) · [Rollback probe](scripts/m2/prove_rollback.py)

**M2 review follow-up, Codex.** Ayush asked for a complete review before proceeding. Codex found that the replay lookup put the resolution note in the request URL and that checking only the last event could miss an earlier discrepancy. Codex moved the lookup fields into a private request body and added full-history checks. Live tests exercised both automatic recovery after a committed response was discarded and rejection of a status update after an earlier event was deliberately altered. [Review evidence](docs/PROGRESS.md)

**Incident scoring follow-up · 28 December 2026, Codex.** Ayush approved starting M3 after the M2 review. Codex implemented the agreed matching and priority formulas and used separately labeled fictional incident families to check the thresholds. One held-out related exam report filed under the wrong category fell below the suggestion threshold. The score is documented and reviewers can find it by manual search. The live check also compared scores, membership and assignment decisions with their saved Frappe records. [T07 fixtures](scripts/m3/match_fixtures.json) · [Verification](docs/PROGRESS.md)

28 December 2026, supplemental reconciliation. Ayush asked Codex to compare every requirement with actual implementation and preserve existing data. The check found functioning incident scoring alongside missing standalone scoring and follow-ups. Codex inspected the live app list and record counts, exercised the pre-change tests, and backed up the two databases before schema work. The earlier research example and human decisions above remain the evidence of candidate judgment.

A live check found a Frappe progress query failure after the worker had accepted a batch. Correcting the count query and replaying the workflow demonstrated why Redis job acceptance alone cannot establish ticket completion.

The second recovery experiment stopped a worker process after 185 committed tickets and used the durable batch to recover the remaining 115. An independent read verified one creation, one start and one resolution for each private ticket. See scripts/supplement/check_scale.py. Ayush authorized a source-only local commit before the clean-clone rehearsal.

The clean-clone check rebuilt fresh environments and created new site and Django databases. It passed duplicate seeding, core HTTP/browser flows and a forced Frappe outage. Codex used cached, checksum-verified upstream archives after a slow download. Follow-up tests verified that simultaneous image requests return a single saved File ID, validated an expired override in the native audit and exercised the keyboard skip link and expired session in Chrome.
