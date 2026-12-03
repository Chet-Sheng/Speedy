---
name: write-plan
description: Write plan.md in plan mode from an accepted spec.md and its intent.md. Covers the files that change, the order of work citing requirement numbers, risks, and the tests that prove each requirement. Interrogate the plan with the engineer, then save the approved plan into the repo beside the spec. Use when the user asks for plan.md or an implementation plan for a change that has a spec or intent. Not for ad-hoc planning of small tasks.
argument-hint: "[path to spec.md | issue #]"
allowed-tools: Bash(gh issue view *) Bash(git log *) Bash(git status *)
---

# Write plan.md

Input: `$ARGUMENTS`

## Repository state (collected at invocation)

```!
echo "repo_root: $(git rev-parse --show-toplevel 2>/dev/null || pwd)"
echo "branch: $(git branch --show-current 2>/dev/null)"
echo "--- existing intent / spec / plan artifacts ---"
find . \( -name .git -o -name .claude -o -name node_modules -o -name .venv -o -name dist -o -name build \) -prune -o -type f -name '*.md' -print0 2>/dev/null | xargs -0 grep -lE '^# (Intent|Spec|Plan):' 2>/dev/null | sort | head -40
true
```

`plan.md` is the third artifact: intent → spec → **plan** → code. It says how the change will be
made: which files, in what order, proven by which tests. It is written before any code, so it can be
reviewed while changing course still means editing a document. It cites the spec's numbers, so a
reviewer can check the plan against the spec, and later the diff against the plan, line by line.

## Altitude

- **Belongs:** the files that change, the order of work, risks, proof, alternatives not taken.
- **Does not belong:** re-deciding the spec. If a requirement looks wrong or the design doesn't fit
  the code, raise it (step 4). Don't plan around it silently.
- **Code** appears only where a step would be ambiguous without it: a signature, a migration
  statement, a config key.
- **Numbers stay in the documents.** `R#`, `D#`, `C#` and issue numbers link the plan to the spec.
  They never go into code, comments, docstrings, error messages or test names. *Proof* maps each
  `R#` to its test, and that map is the traceability.

## Steps

1. **Enter plan mode** with EnterPlanMode, unless the session is already in it. Plan mode keeps the
   work read-only until the engineer approves.
2. **Read the chain.** Find the spec: the path given, or the artifact above whose name or header
   cites the issue number. Then read its intent, any `.notes.md` companion, the issue, and the
   repo's `CLAUDE.md` for commands, test layout and conventions.
   - Spec status not `accepted`: say so and ask whether to go on.
   - No spec: for a small change the intent or the issue can be enough. Say the plan has no spec to
     cite, and number the requirements you plan against (`R1…`) in the plan itself.
3. **Map the change onto the code.** Read the files each requirement touches, their tests, and how
   they are run. Use Explore subagents for broad sweeps. Name real paths, and mark new files
   `(new)`.
4. **Interview the engineer.** Use AskUserQuestion for real choices: approach, sequencing,
   migration, test strategy. Put the recommended option first. Raise any spec problem found in step
   3 here; the engineer decides whether to fix the spec first or plan a recorded deviation.
5. **Draft** with [template.md](template.md) into the plan file that plan mode names. Drop the
   template's guidance comments.
   - **Labels:** every numbered item (steps of *Order of work*, risks, and any `R#` the plan
     numbers itself) starts with a short bold label of a few descriptive words, then the detail:
     `1. **Status endpoint.** Add …`. Where the plan cites the spec's `R#`, `C#` or concerns, use the
     spec's own labels. A reviewer scans the labels first and reads the detail only where it
     matters.
   - **Files that change:** the path, new / changed / deleted, what changes, and which `R#`.
   - **Order of work:** numbered steps, each citing its `R#`. Each step leaves the tests passing,
     so the work can be reviewed or stopped after any step.
   - **Risks:** what could break, the riskiest step and why, and each spec concern that bears on
     the work.
   - **Proof:** for each `R#`, the test (file, and what it asserts) or the check that shows it is
     met. The commands to run. Anything checked by hand.
   - **Alternatives not taken**, each with its reason.
6. **Interrogate the draft** before showing it, and fix what fails:
   - What could this break that *Risks* doesn't list: callers, data already written, config,
     deployment, other consumers?
   - Which step is riskiest, and does it come early enough to fail cheaply?
   - Every numbered step and risk has a label.
   - Every `R#` appears in *Order of work* and in *Proof*. Every spec concern is either a risk or
     marked resolved.
   - The cold-reader test: could an engineer who never saw this conversation implement the change
     from the plan alone? Add whatever they would have to ask.
7. **Call ExitPlanMode** for approval. Revise on feedback until it is approved.
8. **After approval, save the plan first.** Write it beside the spec, following the repo's layout:
   `plans/<same name>.md` next to `specs/`, or `plan.md` in the per-change folder. Set
   `Status: approved` and record the approver and date. Offer to commit it. Then implement in the
   order of work, unless the user only wanted the document. The code says what it does in its own
   terms, with no `R#` or `D#` (see *Altitude*).
9. **Keep it in sync while implementing.** When the implementation departs from the plan, update
   `plan.md` in the same commit and log the change under *Deviations*: what changed and why. The PR
   review checks the diff against this file.
