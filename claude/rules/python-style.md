---
paths:
  - "**/*.py"
---
# Python code style

- **Pydantic fields.** Add `Field(description=...)` to a field whose meaning isn't clear from its name
  and type: units, the reference point of a score or rank, what None or empty means, an inclusive or
  exclusive bound, who sets it. Leave a self-explanatory field (`title: str`, `authors: list[str]`)
  bare. Constraints go in Field arguments (`gt=0`, `min_length=1`), not in prose.
- **Docstrings.** Google style, minimal. One summary line saying what the function or class does.
  Add `Args:`, `Returns:` or `Raises:` only for what the names and types don't already say.
- **Comments.** Rare. Only for a *why* the code cannot express, such as an external quirk or a
  non-obvious constraint. Never restate what the code does.
- **No document references in code.** Code, comments, docstrings, error messages and test names never
  cite specs, plans, intents, tickets, requirement or decision IDs (`R6`, `C16`, `D6`, `#32`), or the
  history of a change. That traceability lives in the docs and the PR.
- **Logic in code, not prose.** Express a workaround or a tricky rule as a well-named function,
  constant, type or validator, with a test that pins the behaviour, rather than a paragraph of
  comment that drifts from the code.
- **Don't propagate.** When nearby code breaks these rules, don't copy its pattern; fix the lines you
  touch.
