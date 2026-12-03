---
name: write-intent
description: Capture a change idea as intent.md, a short proto-spec in the originator's own terms covering the problem, desired outcome, who and what is affected, constraints and open questions. Use when the user wants to write, draft or revise an intent, capture an idea, ticket or incident before design starts, or mentions intent.md. Not for requirements and design (write-spec) or implementation steps (write-plan).
argument-hint: "[issue # | URL | idea in words | path to an existing intent]"
allowed-tools: Bash(gh issue view *) Bash(git log *) Bash(git status *)
---

# Write intent.md

Input: `$ARGUMENTS`

## Repository state (collected at invocation)

```!
echo "repo_root: $(git rev-parse --show-toplevel 2>/dev/null || pwd)"
echo "branch: $(git branch --show-current 2>/dev/null)"
echo "--- existing intent / spec / plan artifacts ---"
find . \( -name .git -o -name .claude -o -name node_modules -o -name .venv -o -name dist -o -name build \) -prune -o -type f -name '*.md' -print0 2>/dev/null | xargs -0 grep -lE '^# (Intent|Spec|Plan):' 2>/dev/null | sort | head -40
true
```

`intent.md` is the first artifact in the chain intent → spec → plan → code. It records **what** is
wanted, **why**, and **under which constraints**, in the originator's words. It is short,
human-readable and version-controlled. The originator or product owner corrects it before it is
committed, and `/write-spec` reads it as its input.

## Altitude

- **Belongs:** the problem as experienced today, who is affected, what better looks like, how
  success is observed, what is out of scope, hard constraints (policy, platform, data, dates), and
  open questions.
- **Does not belong:** requirement lists, schemas, column lists, SQL, module or file names, package
  choices, algorithms, step orders. Those are spec or plan material. A technology appears only when
  it is a real constraint ("must run on Databricks serverless"), never as a proposed solution.
- **Overflow:** when the conversation produces design detail worth keeping (sample findings, a
  candidate approach, measurements), don't grow the intent. Offer to save it as a companion
  `<name>.notes.md` beside the intent; `/write-spec` reads it.
- **Size:** one screen. Past ~80 lines, the intent is carrying design.

## Steps

1. **Gather the input.**
   - Issue number or URL: `gh issue view <n> --json title,body,labels,milestone,comments,url`.
     Copy its acceptance criteria word for word into *Success looks like* and link the issue.
   - Path to an existing intent: read it and revise in place. Keep what the originator wrote; don't
     regenerate it.
   - Free text, or nothing: start the interview from what the user said.
   - Read the repo's `CLAUDE.md` / `README` for vocabulary. Look at code only enough to name the
     affected systems correctly. Don't design.
2. **Interview until the idea is concrete.** Ask what an analyst would ask, a few questions at a
   time, in plain words:
   - What can't be done today, and who feels it? How often, at what cost?
   - What does better look like, and how would you notice it worked?
   - Which users, teams, systems and data are affected?
   - What must not change? What is out of scope?
   - Constraints: policy, security, compliance, platform, budget, dates.
   - What is still unknown or undecided?

   Use AskUserQuestion when the answer is a choice between options, plain questions otherwise. Don't ask what the issue, docs or code already answer: state the assumption and let the user correct it. Stop when every section has content or an explicit "None", success is observable, and every constraint can be checked.
3. **Pick the home and the name.** If the repo already has artifacts (listed above), put the intent
   where its intents live and follow their file naming, e.g. `<issue>-<slug>.md`. If there are none,
   ask once with AskUserQuestion: `docs/intents/<issue>-<slug>.md` (Recommended), or a per-change
   folder `docs/changes/<issue>-<slug>/intent.md`. The spec and plan go beside it by the same rule.
4. **Draft** with [template.md](template.md). Number constraints `C1…` and open questions `Q1…` so
   the spec can answer each by number. Give every numbered item a short bold label of a few
   descriptive words, then the detail: `- C3. **1 GB memory limit.** User code on …`. The same goes
   for success criteria when they are numbered (`AC1…`). A reviewer scans the labels first and
   reads the detail only where it matters; the spec reuses the same labels. Write in the language of the repo's existing docs (default
   English), whatever language the conversation is in. Drop the template's guidance comments.
5. **Have the originator correct it.** Show the draft. Point out what you inferred rather than
   heard. Apply the corrections. The originator owns the intent; you only wrote it down.
6. **Write the file** with `Status: draft`. If the file exists, show what changes before writing.
7. **Check before finishing:**
   - The problem is stated without a solution in it.
   - Success is observable (a number, a behaviour, a check), not "improved" or "better".
   - Out of scope is explicit.
   - No design has leaked in (see *Altitude*).
   - Every constraint, open question and numbered success criterion is numbered and labelled.
8. **Hand off.** Report the path. Offer, don't do: committing it, and posting a link on the issue.
   Next: once the product owner accepts it (status `accepted`, usually by merging it), run
   `/write-spec <path>`.
