---
name: gh-issues
description: Create, read, update and close GitHub issues and GitHub Projects (v2), including GitHub Enterprise hosts such as novonordisk.ghe.com. Every new issue goes into a project and, where one fits, a milestone. Checks open issues for duplicates before creating, and writes issues as goal, indicative approach and "done when" criteria rather than step lists. Use when the user wants to open, file, draft, edit, triage, move, close or list issues or tickets, or to create, link or inspect a GitHub project or milestone.
argument-hint: "[create <idea> | view <#|URL> | edit <#> <change> | close <#> | list [filter] | project <action>]"
allowed-tools: Bash(gh issue view *) Bash(gh issue list *) Bash(gh project view *) Bash(gh project list *) Bash(gh project item-list *) Bash(gh project field-list *) Bash(gh repo view *) Bash(git remote *)
---

# GitHub issues & projects

Input: `$ARGUMENTS`

## Repository context (collected at invocation)

```!
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
url=$(git remote get-url origin 2>/dev/null)
host=$(printf '%s' "$url" | sed -E 's#^(https?://|ssh://)?([^@/]+@)?([^:/]+).*#\3#')
repo=$(printf '%s' "$url" | sed -E 's#^.*[:/]([^/:]+/[^/]+)$#\1#; s#\.git$##')
echo "remote: $url"
echo "GH_HOST=$host  repo=$repo"
export GH_HOST="$host"
owner=${repo%%/*}; name=${repo##*/}
echo "--- projects linked to the repo ---"
gh api graphql -f query='query($o:String!,$r:String!){repository(owner:$o,name:$r){projectsV2(first:20){nodes{number title closed url}}}}' -f o="$owner" -f r="$name" --jq '.data.repository.projectsV2.nodes[]|select(.closed|not)|"#\(.number) \(.title)  \(.url)"' 2>&1 | head -20
echo "--- projects already holding this repo's issues ---"
gh api graphql -f query='query($o:String!,$r:String!){repository(owner:$o,name:$r){issues(first:50,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{projectItems(first:5){nodes{project{number title closed owner{... on Organization{login} ... on User{login}}}}}}}}}' -f o="$owner" -f r="$name" --jq '[.data.repository.issues.nodes[].projectItems.nodes[].project|select(.closed|not)]|group_by(.number)|map("#\(.[0].number) \(.[0].title) (owner \(.[0].owner.login), \(length) issues)")[]' 2>&1 | head -20
echo "--- open milestones ---"
gh api "repos/$repo/milestones?state=open" --jq '.[]|"\(.title)  (due \(.due_on // "none"), \(.open_issues) open)"' 2>&1 | head -20
true
```

## Environment notes

- If `gh` is not found, prefix commands with `PATH=/opt/homebrew/bin:$PATH`.
- Set `GH_HOST` to the host shown above (e.g. `novonordisk.ghe.com`) on every `gh project` and
  `gh api` call. `gh issue` infers the host from the git remote, but `gh project`/`gh api` may not.
- Projects (v2) belong to an org or user, not to a repo. A repo's projects are the ones *linked* to it,
  or the ones that already contain its issues.
- Command recipes (project IDs, field edits, milestones, GraphQL) are in [commands.md](commands.md).

## Operations

### Create an issue

Run all of these before creating anything. Show the user one summary covering steps 1 to 4, then wait
for their OK.

1. **Resolve the project.** Every issue goes into a project.
   - If the user named a project (title, number or URL), use it, even if it lives in another
     repo or org.
   - Otherwise use the project linked to this repo. If there is none, use the project already
     holding this repo's issues (see context above). If exactly one candidate exists, use it and
     say so.
   - Several candidates: ask with AskUserQuestion, listing them.
   - No candidate: ask the user which project to use (list the org's projects with
     `gh project list --owner <org>`), or offer to create one and link it to the repo.
     Don't create an issue without a project.
2. **Check for duplicates.** Search open issues in this repo *and* the open items in the target
   project, which may span several repos. Use 2 or 3 keyword searches drawn from the idea, not only the
   title (see commands.md). Read the body of anything that looks close.
   - Close match found: **stop**. Tell the user which issue(s) it overlaps, what is the same,
     and what is actually different. Suggest the alternatives: comment on the existing issue,
     widen its scope, or make the new work a sub-issue of it.
   - Create the new issue only if the user still wants it after that. Then add
     `Related: #n` to the body, saying how it differs.
3. **Pick a milestone.** If the repo has open milestones, read their titles and descriptions and
   pick the one whose exit criteria this issue moves forward. Say why. If none fits, or the repo
   has no milestones, suggest one (title plus a single exit-criteria sentence, matching the
   naming style of existing milestones, e.g. `M2: Indexing v0.2 - IaC`). Create it only after the user
   confirms. Leaving the issue without a milestone is acceptable when the user says so.
4. **Draft the issue** with [template.md](template.md):
   - Describe **intent, expected outcome and acceptance criteria**, not a step-by-step
     procedure. Implementation belongs to the developer. A short "Indicative approach" is
     fine when it carries real knowledge (constraints, prior art, a known pitfall).
   - Exception: when the task is small and mechanical, or when the user explicitly wants
     the steps spelled out, write a concise checklist instead.
   - "Done when" must be observable: a check someone can run or see, not "improved".
   - Keep it to about one screen. Put background detail in a comment or a linked doc.
   - Title: a short imperative or noun phrase describing the outcome, with no `[WIP]` or ticket noise.
   - Reuse the repo's existing labels only (`gh label list`). Don't invent labels.
   - Infer project fields (Status, Priority, Size, ...) only where the user gave signal. By default,
     leave Status at the project's default or `Backlog`.
5. **Confirm, then create.** Show the user the title, the body, the project, the milestone, labels and fields. Point out which parts you inferred. After the user approves:
   `gh issue create` → `gh project item-add` → set any project fields → report the issue URL.

### Read

- One issue: `gh issue view <n> --json title,body,state,labels,milestone,assignees,projectItems,comments,url`.
  Summarise it. Quote the acceptance criteria word for word.
- List or triage: `gh issue list` with `--search`, `--milestone`, `--label` or `--assignee`. For the
  project board, use `gh project item-list` and group the items by Status.
- Present the result as a compact table (number, title, status, milestone, assignee), not as raw JSON.

### Update

- Show the change as a before/after diff for the title, body or fields, then apply it after the user confirms. Edit
  the body in place and keep what the author wrote. Don't regenerate the whole body to change one line.
- Use `gh issue edit` (title, body, labels, milestone, assignees), `gh issue comment`, or a project field
  edit for Status, Priority, Size and similar fields (see commands.md).
- Moving an issue to another project: add it to the new project first, then remove it from the old one
  only if the user asked to *move* it rather than *also add* it.

### Close / delete

- Closing: use `gh issue close <n> --reason completed|"not planned"`, plus a one-line comment that
  says why or links the PR or duplicate. When closing a duplicate, link the issue it duplicates.
- Deleting an issue or a project can't be undone. Prefer closing it, and delete only after an explicit
  confirmation that names the item.

### Projects

- Create: `gh project create --owner <org> --title ...`, then `gh project link` to the repo.
  Ask first, because creating a project is visible to the whole org.
- View: list the project's fields, options and items. Edit with `gh project edit`; close with
  `gh project close`.

## Rules

- Writes are outward-facing, so never create, edit, close or comment without the user's go-ahead on that
  specific change. Reads need no confirmation.
- Write issues in the language of the repo's existing issues (English by default).
- Link related issues and PRs with `#n` (same repo) or `owner/repo#n`.
- After every write, report the URL and what changed.
