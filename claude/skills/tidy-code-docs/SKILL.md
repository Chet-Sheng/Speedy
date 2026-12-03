---
name: tidy-code-docs
description: Clean up comments, docstrings and pydantic Field descriptions in Python code so they follow the user's style rules. Removes requirement, spec, plan and ticket references (R6, D6, C16, #32), trims comments that restate the code, shortens docstrings to Google style, adds Field descriptions to non-obvious fields, and moves rules written in prose into code. Use when the user asks to tidy, clean up or de-noise comments or docstrings, strip spec references, or document pydantic models, for a diff, a branch, a file or a package. Behaviour-preserving only.
argument-hint: "[paths | empty for the current branch's changes]"
allowed-tools: Bash(git diff *) Bash(git merge-base *) Bash(git status *) Bash(grep *)
---

# Tidy code docs

Input: `$ARGUMENTS`

The rules live in `~/.claude/rules/python-style.md`. Read that file first and apply it as written.
If it is missing, say so and stop. Don't restate or extend the rules here.

## Steps

1. **Scope.** Paths given: those files, and every `.py` file under a given directory. Empty: the
   `.py` files the branch changes, from `git diff --name-only $(git merge-base origin/main HEAD)`
   plus uncommitted changes. Large scope (more than about 15 files): propose batches by package and
   confirm before editing.
2. **Find the obvious offenders.**
   `grep -nE '\b(R|C|D|AC)[0-9]{1,2}[a-z]?\b|#[0-9]{2,}\b|(spec|plan|intent)\.md' <files>`.
   Ruff codes such as `D401` have three or more digits and don't match. Then read each file in full:
   the grep misses prose like "per the spec" and comments that restate the code.
3. **Rewrite**, file by file:
   - A comment that restates the code: delete it.
   - A comment or docstring that carries a real *why*: keep the why in plain words and drop the ID.
   - A rule written in prose (a bound, a fallback, a special case): if the code already enforces
     it, delete the prose. If the code doesn't express it clearly, express it in code only when the
     change preserves behaviour (a named constant, a helper with a telling name, a validator) and a
     test covers it. Otherwise keep a short comment and list it in the report.
   - A pydantic model: add `Field(description=...)` to fields whose meaning isn't clear from name
     and type. Move a trailing `# ...` that explains a field into its description.
   - An error message or log text with an ID: reword it and update the tests that match on it.
   - A test name or test docstring with an ID: rename it after the behaviour it checks.
4. **Don't lose information.** Before deleting a sentence that records a constraint, check that the
   code, a test or the spec states it. If none does, keep it short and plain, and flag it.
5. **Verify.** Run the repo's tests for the touched packages and `ruff check` on the touched files.
   Nothing may change behaviour. Show the diff stat.
6. **Report** per file in one line, then list what moved into code and any comment kept or flagged
   for the user to decide.
