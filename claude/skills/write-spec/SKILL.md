---
name: write-spec
description: Turn an accepted intent.md into spec.md, the requirements and design contract engineering plans against. Covers numbered testable requirements, a design grounded in the existing codebase, how each intent constraint is met, every open question answered or carried forward, and flagged areas of concern with owners, including clashes between policies. Use when the user asks for a spec, for requirements and design, or to take an intent to the design stage.
argument-hint: "[path to intent.md | issue #]"
allowed-tools: Bash(gh issue view *) Bash(git log *) Bash(git status *)
---

# Write spec.md

Input: `$ARGUMENTS`

## Repository state (collected at invocation)

```!
echo "repo_root: $(git rev-parse --show-toplevel 2>/dev/null || pwd)"
echo "branch: $(git branch --show-current 2>/dev/null)"
echo "--- existing intent / spec / plan artifacts ---"
find . \( -name .git -o -name .claude -o -name node_modules -o -name .venv -o -name dist -o -name build \) -prune -o -type f -name '*.md' -print0 2>/dev/null | xargs -0 grep -lE '^# (Intent|Spec|Plan):' 2>/dev/null | sort | head -40
true
```

`spec.md` is the second artifact: intent → **spec** → plan → code. The intent records what is
wanted and why. The spec records what was decided: what will be built, and how it fits the existing
system, so that engineering can plan against it. The intent's owner reviews it but doesn't write it.
It is committed beside the intent, and the pair shows what was asked for and what was decided.

## Altitude

- **Belongs:** numbered, testable requirements. The design at the level a plan can cite:
  components, interfaces, data contracts and schemas, flows, failure and re-run behaviour, security
  and data handling, migration. Decisions and their reasons. How each constraint is met. Concerns.
- **Does not belong:** the file-by-file change list, the order of work, test code or the test
  layout. Those go in `plan.md`. Code appears only as a contract (a signature, a schema, the shape
  of a query) where prose would be ambiguous.
- **Numbers are for documents.** `R#`, `D#` and `C#` let the plan and the PR cite the spec. Code,
  comments, docstrings and test names never carry them.
- **Don't restate the intent.** Link to it. Restate a reason only where a rule would look arbitrary
  without it.

## Steps

1. **Find the intent.** A path: read it. An issue number: find the intent among the artifacts above
   whose name or header cites it. Also read its `.notes.md` companion if there is one, and the
   issue (`gh issue view <n> --json title,body,comments,url`).
   - No intent: say so and offer `/write-intent` first. Continue only if the user says so, and
     then write "no intent" in the header.
   - Intent status not `accepted`: say so and ask whether to go on. If so, the spec stays `draft`
     until the intent is accepted.
2. **Load the rules in force.**
   - Policy and standards skills available in this session (security, compliance, brand, UX, API,
     data). Apply each one that bears on the change and list it under *Policies applied*.
   - The repo's `CLAUDE.md` / `AGENTS.md`, ADRs (`**/decisions/*.md`, `**/adr/*.md`),
     architecture docs, and any upstream spec the intent links to.
3. **Ground the design in the code.** Read what the change touches: entry points, data models,
   interfaces, config, and the patterns already used for similar work. Use Explore subagents for
   broad sweeps, in parallel for independent areas. Extend an existing pattern rather than invent
   one, and name the pattern you follow. When a fact can only be learned by running something
   (data shape, volume, a package's behaviour), don't guess: make it a concern or propose a spike.
4. **Draft** with [template.md](template.md). Drop its guidance comments.
   - **Labels:** every numbered item (`R#`, `D#`, concerns, and the intent's `C#`, `Q#` and `AC#`
     where they are repeated) starts with a short bold label of a few descriptive words, then the
     detail: `- R6. **No chunk below the minimum.** Every text chunk has …`. In a table, the label
     goes in the first text column. Reuse the intent's labels for its `C#`, `Q#` and `AC#`, word
     for word, so the two documents read as one; don't repeat the label's wording in the detail.
     A reviewer scans the labels first and reads the detail only where it matters.
   - **Requirements `R1…`:** one observable behaviour each, phrased so a test or a query can prove
     it. Each traces to the intent's problem, outcome or success criteria; cite the issue's
     acceptance criteria (`AC2`) where they exist. A requirement that traces to nothing is either
     out of scope or a flagged addition.
   - **Design:** what meets the requirements. Record each non-obvious choice as a decision `D1…`
     with its reason and the main alternative rejected. For UI work, link the approved mock instead
     of describing it.
   - **Constraints:** one row per intent `C#`, naming what meets it (`R#`, `D#`). A constraint you
     can't meet becomes a concern, never a silent omission.
   - **Open questions:** one entry per intent `Q#`. Either answered, citing the `D#` that settles
     it, or carried forward as a concern.
   - **Areas of concern**, numbered: the problem, why it matters, a proposed resolution, and an
     owner (a team or policy owner, never "TBD"). Flag every place where two policies or
     constraints contradict and you can't satisfy both as written. Never resolve such a clash
     silently.
   - **Intent or issue wrong or incomplete:** don't edit them. List the proposed edits under
     *Changes to the intent and issue*.
   - **Writing style.** The reader must take in each sentence on one pass.
     - One idea per sentence, about 20 words or fewer. Where a sentence chains claims with `;`,
       `:` or `, so`, split it.
     - Citations (`R#`, `D#`, `C#`, `AC#`, concern numbers) go at the end of a sentence or
       paragraph, never in the middle of a clause.
     - Table cells hold a phrase or one short sentence, about 25 words at most. When a decision's
       reason or rejected alternative needs more, keep the cell short and put the rest in a
       paragraph under the table, headed by the `D#` and its label.
     - State each fact once, where it is defined: a requirement, a decision or a design section.
       Elsewhere, cite it rather than reword it. Rewording makes a reader check whether it says
       something new.
     - A step or paragraph that covers several mechanisms is split, one mechanism each.
     - Prefer the active voice and a concrete subject ("the task deletes …", not "… are deleted").
5. **Review it as the intent's owner will**, and fix what fails:
   - It solves the problem the intent states, and nothing larger.
   - Every intent constraint and open question is accounted for, by number.
   - Every numbered item has a label, and the labels alone tell a reviewer what the spec decides.
   - Every requirement is testable, and none is a design choice in disguise.
   - Concerns are specific, owned, and ordered by how much they block.
   - Each decision makes sense to a reader who never saw this conversation.
   - It follows *Writing style*. Outside code blocks, no sentence runs over about 30 words and no
     table cell over about 25. No fact is stated in two places.
6. **Write the file** beside the intent, following the repo's layout: `specs/<same name>.md` next to
   `intents/`, or `spec.md` in the per-change folder. Set `Status: ready for review`. If the file
   exists, revise it in place and show what changes.
7. **Hand off.** Lead the summary with the concerns and their owners, since the reviewer resolves
   those first. Offer, don't do: committing it, and linking it on the issue. Next: once it is
   accepted, run `/write-plan <spec path>`.
