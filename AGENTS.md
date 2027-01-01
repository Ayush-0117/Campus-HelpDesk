# Campus Helpdesk operating instructions

Ayush is building the Software Developer Internship Assignment 2026–27. Keep changes straightforward to explain in a live walkthrough. Use fictional data only.

## Work and verification

- Read [Assignment](docs/ASSIGNMENT.md), [Architecture](docs/ARCHITECTURE.md), [Setup](docs/SETUP.md) and [Testing](docs/TESTING.md). Check applicable nested instructions, the working tree, existing code and test evidence. Preserve user changes.
- Work on the earliest outstanding prerequisite unless Ayush chooses a step. For incremental fixes, state the goal, requirement IDs, files and checks, implement one step and verify it before advancing. At the end, report changed files, commands, actual results, blockers and the next action. Put durable verification evidence in Testing and keep genuine AI decisions in [AI usage](AI_USAGE.md) or [Research log](docs/RESEARCH_LOG.md). Never fabricate a result, approval or personal decision.
- The assignment governs mandatory behavior. Ask before changing a locked design to resolve a genuine conflict with the brief. Maintain the API contract, fixture instructions and `.env.example` as related behavior changes.
- Preserve private records and credentials. No destructive reset, public sharing, push or submission without authorization. The candidate controls review access, recording and submission.

## Required behavior

- Use React JavaScript/JSX, Vite, Tailwind, Axios and React Router. Use Django REST Framework with sessions, CSRF, Groups and Django Unfold. Keep one browser origin, a neutral light interface, text labels for status and priority, keyboard access, reduced motion and common Student/Staff views.
- Send all ticket traffic, including files, through specific Django endpoints to real Frappe Helpdesk. Keep Frappe credentials, raw responses, unrestricted filters and generic proxies away from the browser. Keep Frappe as the sole owner of tickets, events, incidents, notices, reports, evidence links and audit data. Use separate logical MariaDB databases and users on one server, persistent Frappe private storage and Redis for Frappe queues and caching. No shadow tickets, direct Django SQL on the Frappe database, alternative database engine or extra queue platform. Test doubles are allowed in isolated checks. Demonstrate real integration.
- Validate title, description, category and session requester email in Python. Map category to HD Ticket Type, create Open and list newest first with category/status filtering and persisted detail and history.
- Enforce Open → In Progress → Resolved. Reject skipped, reversed and repeated transitions. Require a trimmed resolution note. Replay the same operation to return its original result. Configure In Progress and document reproduction. Each individual or bulk ticket change writes status and timestamped history with any note in one Frappe transaction. Test rollback, concurrency and replay. Prefer supported Frappe operations in the small extension and keep upstream code untouched.
- Authenticate application operations and authorize actions and ownership on lists, detail, history, follow-ups and files. Derive the requester UUID and email from the session. Campus Staff never implies Django `is_staff`. Keep Support separate from account administration. Only an exact eligible campus ID and email pair from the roster can self-register as Student or Staff.
- Preserve private images, category and subtype classification, full ranked duplicate matching and dynamic priority, incident ownership, per-ticket bulk recovery and reviewed notices and reports. Require human confirmation for links, preserve reporter privacy and standalone tickets, and save scoring version and breakdown. Thresholds remain provisional. Never publish private attachments or internal notes.
- Keep the agreed scope. Excluded features include unrestricted signup, messaging, voting, email, advanced analytics, generative ticket processing, Kubernetes and public deployment.
