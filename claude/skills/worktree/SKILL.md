---
name: worktree
description: Interactively create and enter a git worktree for the current Claude Code session, list worktrees, or exit and clean one up. Usage - /worktree [name] | list | exit
argument-hint: "[name] | list | exit"
disable-model-invocation: true
allowed-tools:
  - Bash(git status *)
  - Bash(git log *)
  - Bash(git branch *)
  - Bash(git rev-parse *)
  - Bash(git worktree list *)
  - Bash(git worktree add *)
  - Bash(git stash list *)
  - Bash(git check-ignore *)
---

# /worktree

Arguments: `$ARGUMENTS`

## Repository state (collected at invocation)

```!
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "repo_root: $(git rev-parse --show-toplevel)"
  echo "main_checkout: $(dirname "$(cd "$(git rev-parse --git-common-dir)" && pwd)")"
  echo "in_linked_worktree: $( [ "$(cd "$(git rev-parse --git-dir)" && pwd)" != "$(cd "$(git rev-parse --git-common-dir)" && pwd)" ] && echo yes || echo no )"
  echo "current_branch: $(git branch --show-current 2>/dev/null || echo detached)"
  echo "head: $(git rev-parse --short HEAD 2>/dev/null || echo none)"
  echo "default_remote_branch: $(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null || echo unknown)"
  echo "worktrees_dir_ignored: $(git check-ignore -q .claude/worktrees/ 2>/dev/null && echo yes || echo no)"
  echo "baseRef_setting: $(grep -h '"baseRef"' ~/.claude/settings.json .claude/settings.json .claude/settings.local.json 2>/dev/null | tr -d ' ' | head -1)"
  echo "lockfiles: $(ls uv.lock poetry.lock requirements.txt package-lock.json pnpm-lock.yaml yarn.lock bun.lockb Cargo.lock go.sum Gemfile.lock 2>/dev/null | tr '\n' ' ')"
  echo "ignored_env_files: $(for f in .env .env.*; do [ -f "$f" ] && git check-ignore -q "$f" && printf '%s ' "$f"; done 2>/dev/null)"
  echo "--- git status --short (first 40) ---"
  git status --short 2>/dev/null | head -40
  echo "--- git worktree list ---"
  git worktree list 2>/dev/null
else
  echo "NOT_A_GIT_REPO"
fi
true
```

## Routing

Look at the first word of the arguments:

- `list` → **List flow**
- `exit` → **Exit flow**
- anything else (or empty) → **Create flow**, treating the argument (if any) as the worktree name

If the state above says `NOT_A_GIT_REPO`, tell the user worktrees need a git repository and stop.

---

## List flow

Present `git worktree list` as a short table: path, branch, HEAD, and mark which one this session is in. Flag any under `.claude/worktrees/` as Claude-managed. Then stop.

---

## Create flow

### 1. Preconditions
- If `in_linked_worktree: yes`, tell the user they're already in a worktree and ask (AskUserQuestion) whether to create another one from here or stop. New worktrees always go under the **main checkout's** `.claude/worktrees/`, never nested inside a worktree.
- Validate the name if one was given: `/`-separated segments of letters, digits, `.`, `_`, `-`; max 64 chars. If invalid or already used by an existing worktree path, ask for another.

### 2. Ask the user (one AskUserQuestion call, only the questions that apply, max 4)

1. **Name** (only if not given): offer 2-3 short kebab-case suggestions based on the current branch or recent work. The user can type their own via "Other".
2. **Base** — where the new branch starts:
   - `Current HEAD (<current_branch> @ <head>)`, which includes local commits but not uncommitted changes
   - `<default_remote_branch> (fresh)`, a clean start from the remote default branch (run `git fetch` first)
   Recommend current HEAD when the current branch isn't the default branch; otherwise recommend fresh.
3. **Uncommitted changes** (only if `git status --short` is non-empty):
   - `Leave them here` (Recommended)
   - `Copy into worktree`, keeping them in both places
   - `Move into worktree`, so they're removed from here
   If they pick copy or move with a *fresh* base, warn that the stash may conflict.
4. **Setup** (multiSelect; only include options that apply):
   - Install dependencies (name the detected tool, e.g. `uv sync`, `npm ci`, `pnpm install --frozen-lockfile`)
   - Copy gitignored env files (list them from `ignored_env_files`)
   - Add `.claude/worktrees/` to `.gitignore` (only if `worktrees_dir_ignored: no`). Note that this edits the main checkout.

### 3. Create the worktree
Run from the main checkout root. Use the name as the branch name.
- If the branch already exists, ask whether to check out the existing branch (omit `-b`) or choose a different name.
- Fresh base: `git fetch origin` first, then use `<default_remote_branch>` as the start point.

```
git worktree add -b <name> .claude/worktrees/<name> <HEAD | default_remote_branch>
```

### 4. Carry uncommitted changes (if chosen)
The stash is shared across worktrees:
- **Move**: `git stash push -u -m "worktree:<name>"` in the main checkout, then `git stash pop` inside the new worktree.
- **Copy**: same push, then immediately `git stash apply` in the main checkout to restore it, then `git stash pop` inside the new worktree.
If a pop or apply conflicts, stop and report. The stash entry is kept, so nothing is lost. Tell the user which `stash@{n}` it is.

### 5. Enter the worktree
Call **EnterWorktree** with `path: <main_checkout>/.claude/worktrees/<name>`. From now on the session's working directory is the worktree.

### 6. Setup (if chosen)
- Copy the listed env files from the main checkout into the worktree root (`cp`, never symlink).
- Run the dependency install inside the worktree.
- Append `.claude/worktrees/` to the main checkout's `.gitignore`.

### 7. Report
Briefly confirm: path, branch, base commit, what was carried over, and what setup ran. Then add:
- To browse it in VS Code: `code <worktree path>` (the current window's Explorer still shows the main checkout)
- When finished: `/worktree exit`

---

## Exit flow

1. If `in_linked_worktree: no`, say this session isn't in a worktree, show `git worktree list`, and stop. Don't remove anything without the user naming a specific worktree.
2. Show what's at stake in the current worktree:
   - `git status --short`
   - commits not on the main checkout's branch: `git log --oneline <main checkout branch>..HEAD`
   - whether the branch has an upstream / is pushed
3. Ask (AskUserQuestion):
   - `Keep worktree and branch`, just return to the main checkout (Recommended if there are uncommitted changes or unpushed commits)
   - `Remove worktree, keep branch`
   - `Remove worktree and delete branch`
   If they choose a remove option and there are uncommitted changes, ask a second explicit confirmation (or offer to commit first). If they delete a branch with unmerged commits, confirm that too.
4. Call **ExitWorktree** with `action: "keep"` to return the session to the main checkout. If it reports no active worktree session, continue from the main checkout path anyway.
5. Removal, run from the main checkout:
   - `git worktree remove .claude/worktrees/<name>` (add `--force` only if the user confirmed discarding changes)
   - `git branch -d <name>` (use `-D` only if the user confirmed deleting unmerged commits)
6. Report what was kept and what was removed.

## Rules
- Never discard uncommitted work or unmerged commits without explicit confirmation in this conversation.
- Never push, and never modify the main checkout beyond what the user picked (stash ops, `.gitignore` line).
- Keep questions short, and put the recommended option first, labeled "(Recommended)".
