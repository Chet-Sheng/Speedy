# spec.md template

Follow the header and banner style of the repo's existing artifacts if it has any; keep these
sections. Add design subsections as the change needs; omit those that don't apply.

```markdown
# Spec: <title>

| | |
|---|---|
| Source | [intent](<relative path>) · <issue link> |
| Status | ready for review <!-- draft → ready for review → accepted --> |
| Policies applied | <skills, ADRs and standards applied, or "none found"> |
| Depends on | <optional: issues, specs, merged PRs> |
| Consumers | <optional: what reads this change's output> |

> **Per-change record, not ground truth.** Kept current while <issue> is open, frozen once its PR
> merges; after that the code is authoritative.

## Summary

<3–6 sentences: what will be built, and the one or two decisions that shape it.>

## Scope

**In scope:** ...

**Out of scope:** ... <from the intent, refined>

## Requirements

- R1. **<label>.** <one observable behaviour> (AC1)
- R2. **<label>.** ...

## Design

<Subsections as needed: Data model / Interfaces / Flow / Failure, re-runs and concurrency /
Security and confidentiality / Migration / Cost and scale. Tables for schemas and options.>

### Decisions

| # | Decision | Why | Rejected alternative |
|---|---|---|---|
| D1 | **<label>.** ... | ... | ... |

## How each constraint in the intent is met

| Constraint | Met by |
|---|---|
| C1. **<intent's label>.** | R3; D2 |

## Open questions from the intent

- Q1. **<intent's label>.** Answered: ... (D2).
- Q2. **<intent's label>.** Not answered. Carried forward as concern 1.

## Areas of concern

1. **<label>.** <The problem.> <Why it matters.> Proposed: <resolution>. Owner: <team or policy owner>.

## Changes to the intent and issue

<Proposed edits, or "None".>
```

## Example (for calibration; don't copy)

```markdown
# Spec: claims status self-service

| | |
|---|---|
| Source | [intent](../intents/claims-status.md) (J. Ortiz, claims operations) |
| Status | ready for review |
| Policies applied | secure-api-review, brand-voice, portal-ux |

## Requirements

- R1. **Status of each open claim.** A signed-in customer sees status, next step and expected date
  for each open claim.
- R2. **Four states.** Status is one of: received, in review, approved, paid.
- R3. **Three fields only.** The response carries those three fields and nothing else.
- R4. **At most 60 seconds old.** What the customer sees is never older than that.

## Design

- New endpoint `GET /claims/{id}/status` in claims-api, behind the gateway JWT.
- claims-api reads the claim from claims-core. The portal never calls claims-core.
- New StatusPanel on the portal claims page. It caches each answer for 60 seconds.

## How each constraint in the intent is met

| Constraint | Met by |
|---|---|
| C1. **No new PII.** | R3. None of the three fields is tagged pii in the schema. |
| C2. **Existing login only.** | The gateway JWT. No new login, token or role. |

## Open questions from the intent

- Q1. **Loss adjusters.** Not answered. Carried forward as concern 1.

## Areas of concern

1. **Loss adjusters left out.** Loss adjusters have no portal account. Giving them access breaks C2, so they are left out of
   this spec. Owner: security.
2. **Date shown vs. date promised.** The portal-ux skill says every status shows a date. The brand-voice skill says never to state a
   payment date as a commitment. Both can't be satisfied as written. Proposed label: "Estimated
   date". Owner: compliance.
3. **claims-core rate limit untested.** claims-core allows 50 requests a second. The 60-second cache should keep the portal under that,
   but nobody has load tested it. Owner: claims-core team.

## Changes to the intent and issue

None.
```
