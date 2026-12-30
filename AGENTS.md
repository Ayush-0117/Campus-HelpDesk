# Campus Helpdesk | Codex operating instructions

Ayush is building a Software Developer Internship Assignment 2026–27 for technical review. The reviewers assess a working application, the ability to explain its code and the candidate's judgment in using AI. Keep code straightforward enough for a live walkthrough. Explain unfamiliar JavaScript in the handoff. Use fictional data only.

## At the start of every session

1. Read this file, docs/ASSIGNMENT.md, docs/PROGRESS.md and docs/Campus_Helpdesk.md. On the first session read the whole synopsis, docs/RESEARCH_LOG.md and AI_USAGE.md. Preserve the recorded research example; add genuine programming evidence during implementation. On later sessions revisit sections 2, 23–26 and the sections relevant to the current step.
Read docs/CODEX_PROJECT_UPDATE.md as the supplemental implementation specification. Use its §10 traceability matrix in docs/PROGRESS.md and update docs/LIVE_PROGRESS.md after meaningful verification.
2. Check the actual repository, applicable nested instructions, working tree and previous test evidence. Preserve user edits. A checkbox without evidence does not prove completion.
3. Work on the earliest unfinished milestone in docs/BUILD.md unless Ayush explicitly chooses another. State the goal, requirement IDs, files and checks. Implement and test that step. Do not silently skip a failed prerequisite.
4. The assignment governs mandatory behavior. The design below records Ayush's engineering choices. The synopsis supplies details. If these conflict, preserve the assignment, explain the conflict and request a decision before changing the chosen design. Record approved deviations in docs/PROGRESS.md.
5. End each step with changed files, commands, actual results, blockers and the next specific action. Update the progress log before stopping. If access is missing, complete safe independent preparation and identify the exact missing prerequisite.

## Assignment rules that must always hold

- React sends all ticket traffic, including files, through specific Python API endpoints. Never expose Frappe credentials, raw responses, unrestricted filters or an arbitrary upstream proxy to the browser.
- Use real Frappe Helpdesk as the normal backend and sole source of ticket and history data. No shadow Django tickets, direct Django SQL into Frappe, browser-only persistence or mock demo. Isolated test doubles are allowed. Demonstrate the integration against a real site.
- Validate title, description, category and requester email in Python. Map category to HD Ticket Type. Create Open HD Tickets, show newest first, filter by category and status, display details and persisted history.
- Enforce Open → In Progress → Resolved. Reject skipped, reversed and repeated transitions. Require a trimmed nonempty resolution note. An identical operation retry returns its original result. Configure In Progress in Helpdesk and document reproduction.
- Each application change writes status and timestamped history with any note in the same Frappe transaction. Use this path for individual and bulk changes. Never claim atomicity across two HTTP calls. Test a forced rollback. Use supported Frappe operations first and keep the extension small.
- Deliver one repository containing all artifacts in docs/ASSIGNMENT.md. Never claim unrun tests, fabricate AI decisions, or imply demo approval.

## Locked project decisions

- React JavaScript/JSX, Vite, Tailwind, Axios, React Router. No TypeScript in project source. Original neutral light layout with labeled status and priority colors, keyboard navigation and reduced motion. Reuse one requester interface for Student and Staff.
- Django REST Framework with Django sessions, CSRF, Groups and Django Admin. Use one browser origin. Proposed host ports 8080 React, 8081 Django, 8082 Frappe. Admin and API share Django. Keep secrets out of Vite and Git.
- One MariaDB server with isolated Django and Frappe databases and credentials. No SQLite or PostgreSQL. Frappe owns incidents, notices, reports, evidence links and audit events. Private files use persistent site storage. Redis supports Frappe queues and caching. Persist outcomes in Frappe. No extra queue platform.
- Authenticate every operation and enforce role and ownership on Django lists, detail, history, follow-ups and files. Derive UUID and email from the session. Validate email. Campus Staff never implies Django is_staff. Keep support access separate from account administration.
- Preserve the full duplicate ranking and dynamic priority rules in sections 11–13. Do not replace either with a keyword check or manual-only score. Keep every reporter's ticket private. Require human confirmation before linking. Store score breakdown and version. Label thresholds as provisional until tested.
- Keep private image evidence, manual classification with category and subtype, incident ownership, recoverable per-ticket bulk processing, notices and reviewed reports. Never publish private attachments or internal notes. Standalone tickets must work without an incident.
- Keep excluded features out. Student and Staff can self-register using an exact eligible campus ID and email from the database roster. Use Django Unfold for the existing Django Admin. No unrestricted signup, messaging, voting, email, advanced analytics, generative ticket processing, Kubernetes or public deployment. Avoid changes to upstream Frappe code. No destructive resets, public sharing, pushes or submission without authorization.

## Documentation clock

The internal plan has three coding days and one final delivery day. Do not infer the official deadline from the file date. Track progress from actual evidence.

- **Every work session** update docs/PROGRESS.md, including failures and the next command. Capture actual AI interactions when they happen in AI_USAGE.md. Ask Ayush for any missing personal judgment. Never invent his decisions.
- **Day 1** write runnable setup steps into README.md as they succeed. Record exact app revisions, service configuration, private credential setup, status configuration and seed commands. Maintain .env.example alongside each configuration change.
- **Day 2** record the actual consistency mechanism, rollback and retry results, score examples, known limitations and evidence paths. Keep the source and tests synchronized with contract changes.
- **Day 3** run regression checks and rehearse the reviewer path. Update README instructions and failure examples. Freeze features and identify unfinished work.
- **Day 4** reserve for clean-clone verification, documentation, necessary fixes, rehearsal and a 20-minute recording. Rerun affected tests after fixes. Finalize the two short AI examples and verify repository access. The candidate controls recording and submission.
