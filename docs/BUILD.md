# Milestone execution guide

Start at M0 in a new repository. When resuming, verify the previous milestone against its evidence. Work one milestone at a time. Use the full architecture, example JSON, formulas and edge cases in Campus_Helpdesk.md. Do not convert proposed values into verified facts.

## M0 — establish a live integration before feature work

1. Inspect existing files and local instructions. Check for an existing Git repository before using Git. On Fedora collect non-sensitive results with the commands below. Missing host tools can be supplied by containers. Do not dump environment variables.

       pwd
       ls -la
       git --version
       docker version
       docker compose version
       free -h
       df -h .
       ss -ltn
       python3 --version
       node --version

2. Check ports 8080–8082. Inspect the upstream Helpdesk setup linked in synopsis section 27. Target matching version-16 Framework and Helpdesk, MariaDB 11.8, Redis and a shared site volume. Confirm compatible image, dependencies and site hostname before pinning. Use Django 5.2 LTS in its own environment. Verify actual versions. Avoid assuming the developer's machine has Docker or using a remote service without permission.
3. Prepare repeatable local Compose configuration, protected secrets, ignore rules, site initialization and sample loading. Keep the two database users isolated. Check worker and web processes use the same app code. Do not overwrite existing configurations. Only create files needed for the current step.
4. Start the site and verify the actual installed app list. Inspect HD Ticket fields, required contact mapping, ticket type and status metadata. Configure In Progress with Open category and Open as default. Retain required built-in statuses. Document an idempotent setup patch or fixtures.
5. From server-side Python using restricted credentials, create one fictional Open HD Ticket, fetch it by ID and verify the type, email and persisted state in Helpdesk. Use a disposable test site. Confirm unauthenticated access cannot retrieve it. Log sanitized proof, actual commands, branch commits, site routing and README changes. Never print a token.
6. If prerequisites fail, capture the exact error, remaining unverified steps and a safe next command. Continue any independent M0 setup work. Do not report a working integration using fake data stores.

**Exit** only when real read/write, version evidence, reproducible setup notes and private access are verified. The first smoke test is an infrastructure check. All application traffic from React goes through Django.

## M1–M6

|Day|Step and code boundaries|Evidence required before completion|
|---|---|---|
|1|M1 accounts, core client, ticket serializers, list/detail and minimal React form. Define the custom user before first Django migrations.|T01–T02, two-user isolation, idempotent creation, real browser requests.|
|1|M2 extension, status and event writes, history UI, revision handling.|T03–T05. Force rollback, race two requests, reload and show only valid events.|
|2|M3 pure scoring code and labeled fixtures, review and assignment.|T07. Unit-test the 87-point example, age floors and urgent exam override. Record measured performance separately from formula examples.|
|2|M4 private evidence, batch jobs, reconciliation and notices/reports.|T06, T08, T09. Simulate interruption and verify no duplicate events. Flag any untested 300-ticket scenario.|
|3|M5 finish JavaScript screens, role navigation, file retries, publication preview, Admin and progress polling.|Re-run T01–T09. Check reduced motion, narrow screens, loading, empty states and failure recovery. Freeze scope.|
|4|M6 clone into a separate clean directory, use isolated volumes and follow the README literally.|T10. Fix setup defects, recheck changed paths, finalize documentation, review video and verify access.|

T01–T10 are defined in synopsis section 23. A failing extension is a recorded risk. Do not hide it, remove required checks or weaken the algorithms to meet a date. Escalate schedule conflicts to Ayush. The mandatory path takes priority.

The supplemental acceptance contract is [CODEX_PROJECT_UPDATE.md](CODEX_PROJECT_UPDATE.md). Track each §10 ID in PROGRESS.md. Complete M1 Admin/catalogue and M2 follow-up compatibility before M3 standalone priority, then M4 durable operations and publication, M5 integration and M6 recovery. Preserve the recorded exits for the original tests separately from these supplemental checks.
