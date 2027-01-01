# Assignment requirements

This is the repository's offline summary of the Software Developer Internship Assignment 2026–27. The issuer's brief controls if wording differs. It asks for a working campus software helpdesk and a technical discussion of the implementation and AI use. [Original brief](https://docs.google.com/document/d/1Wx2sUH9kY9iD32wm2a5tHspoQs5Z6GMeWVdb6O8xIyk/edit)

| ID | Required outcome |
| --- | --- |
| R01 Create | Python validates the title, description, category and requester email. Map category to HD Ticket Type and create an Open HD Ticket in real Frappe Helpdesk. |
| R02 Browse | Show newest tickets first, filter by category and status, and open a ticket with its current status and persisted history. |
| R03 Resolve | Enforce Open → In Progress → Resolved and require a nonblank resolution note. Reject skipped, reversed and repeated transitions. |
| R04 Integrity | Persist status and a timestamped history event with any note together in Frappe. Explain and demonstrate the consistency mechanism. |
| R05 Integration | React JavaScript uses specific Python API endpoints for all ticket actions. Python talks to Frappe Helpdesk and returns scoped fields. |
| R06 Delivery | Provide one accessible GitHub repository, source, Frappe configuration or customizations, repeatable fictional sample loader, private configuration instructions, tested versions, a README and two AI use examples. Verify setup from a fresh clone. |

The assignment requires the standalone workflow. Roles, roster-based signup, private image evidence, incident coordination, priority and publications extend it. Public deployment, email notifications, SLA configuration and a second database engine are outside the required scope. [Manual walkthrough](../README.md#manual-reviewer-checklist) · [Requirements-to-tests matrix](TESTING.md#assignment-traceability)

## Review and submission

- Supply React and Python source, the Frappe extension and configuration, the fictional seed, [.env.example](../.env.example) with placeholders, and [setup](SETUP.md) and [verification](TESTING.md) instructions. List Frappe and Helpdesk versions and revisions actually used.
- Prepare two short [AI usage examples](../AI_USAGE.md), one programming task and one other task. Include real prompts, decisions, verification and relevant artifacts. At least one example must explain a human decision that changed the AI outcome.
- The brief gives one week from receipt. Confirm the actual receipt date and reviewer access. If the repository is private, grant access before submitting. The brief links to the form's edit address. Confirm the published responder link with the issuer before using it to submit. [Form link as supplied in the brief](https://docs.google.com/forms/d/1Ac_IDpyWfZSewwMwfy5AHEU_6KzTpbh6gqQmqU1zXzU/edit)

The brief describes a 20-minute discussion. Its suggested allocations total 25 minutes including questions. A practical 15-minute core rehearsal covers five minutes for local setup and known Frappe versions, three for create/filter/resolve and history, three for tracing the status write and rollback, and four for the two AI examples. If time allows, show private evidence, incident review and recovery. Confirm with the issuer whether a recording can replace the live discussion.
