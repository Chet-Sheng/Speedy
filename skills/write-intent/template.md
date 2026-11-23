# intent.md template

Follow the header and banner style of the repo's existing artifacts if it has any; keep these
sections.

```markdown
# Intent: <short title>

| | |
|---|---|
| Source | <issue link, ticket, alert, or "conversation with <name>, <date>"> |
| Author | <originator> (<role or team>) |
| Status | draft <!-- draft → accepted | rejected. The product owner decides; merging records it --> |
| Date | <YYYY-MM-DD> |

> **Per-change record, not ground truth.** Kept current while <issue> is open, frozen once its PR
> merges; after that the code is authoritative.

## Problem

<What can't be done today, who feels it, how often, what it costs. The originator's words. No
solution.>

## Proposed outcome

<What is true once this is done, seen from the affected users' side.>

## Success looks like

<Observable checks. The issue's acceptance criteria, word for word, if it has any. If they are
numbered, give each a short bold label.>

- AC1. **<label>.** ...

## Affected users and systems

<People, teams, systems, data. Names only, not how they change.>

## Out of scope

- ...

## Constraints

- C1. **<label>.** ...

## Open questions

- Q1. **<label>.** ... <who can answer it, if known>
```

## Example (for calibration; don't copy)

```markdown
# Intent: claims status self-service

| | |
|---|---|
| Source | conversation with J. Ortiz, 2026-03-02 |
| Author | J. Ortiz (claims operations) |
| Status | draft |
| Date | 2026-03-02 |

## Problem

Customers phone the contact center to ask where their claim is. Handlers spend roughly a third of
call time on status-only queries.

## Proposed outcome

Customers see claim status, next step and expected date in the portal.

## Success looks like

- Status-only calls fall by half within three months of launch.
- A signed-in customer finds the status of an open claim without calling.

## Affected users and systems

Customers, claims handlers, the portal team, the claims-core API.

## Out of scope

- Changing a claim from the portal.

## Constraints

- C1. **No new PII.** No new PII in the portal session.
- C2. **Existing login only.** The portal's existing authentication, with no new login or role.

## Open questions

- Q1. **Loss adjusters.** Do third-party loss adjusters need access too? (claims operations)
```
