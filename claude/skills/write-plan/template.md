# plan.md template

Follow the header and banner style of the repo's existing artifacts if it has any; keep these
sections.

```markdown
# Plan: <title>

| | |
|---|---|
| Source | [spec](<relative path>) · [intent](<relative path>) · <issue link> |
| Status | draft <!-- draft → approved → implemented --> |
| Approved by | <engineer>, <YYYY-MM-DD> |

> **Per-change record, not ground truth.** Kept current while <issue> is open, frozen once its PR
> merges; after that the code is authoritative.

## Files that change

| File | Change | For |
|---|---|---|
| `path/to/module.py` | changed: <what> | R1, R2 |
| `path/to/new_module.py` (new) | <what> | R3 |
| `tests/path/to/test_module.py` | <what it covers> | R1–R3 |

## Order of work

1. **<label>.** <step> (R1, R2)
2. **<label>.** <step> (R3)

## Risks

- **<label>.** <what could break, and how the plan guards against it> (spec concern 3)
- Riskiest step: <n>, because <why>.

## Proof

| Requirement | Shown by |
|---|---|
| R1 | `tests/...::test_name`: asserts <what> |
| R2 | <query or manual check> |

Commands: `<how to run the tests and checks>`

## Alternatives not taken

- <option>, because <reason>.

## Deviations

None yet. <!-- During implementation: what departed from the plan, why, and in which commit. -->
```

## Example (for calibration; don't copy)

```markdown
# Plan: claims status self-service

| | |
|---|---|
| Source | [spec](../specs/claims-status.md) · [intent](../intents/claims-status.md) |
| Status | approved |
| Approved by | A. Chen, 2026-03-09 |

## Files that change

| File | Change | For |
|---|---|---|
| `portal/src/claims/StatusPanel.tsx` (new) | the panel, with a 60-second cache | R1, R4 |
| `claims-api/routes/status.py` | new `GET /claims/{id}/status` behind the gateway JWT | R1–R3 |
| `claims-api/tests/test_status.py` | endpoint tests | R2, R3 |

## Order of work

1. **Status endpoint.** Add it behind the existing auth (R1, R2, R3).
2. **Status panel.** Build it against the endpoint, with the 60-second cache (R1, R4).
3. **Navigation.** Wire the panel into the portal nav.

## Risks

- **claims-core rate limit.** It allows 50 requests a second, so the panel must cache (spec concern 3).

## Proof

| Requirement | Shown by |
|---|---|
| R2 | `test_status.py` covers the four claim states |
| R3 | `test_status.py` fails on any extra field |
| R1, R4 | screenshot matches the approved mock; cache headers checked by hand |

## Alternatives not taken

- Polling claims-core from the portal, because the spec forbids the portal calling claims-core.

## Deviations

None yet.
```
