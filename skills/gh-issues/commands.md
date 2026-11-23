# Command recipes

Set `GH_HOST=<host>` (e.g. `novonordisk.ghe.com`) on every call. Prefix with
`PATH=/opt/homebrew/bin:$PATH` if `gh` isn't found. `O`=owner/org, `R`=repo, `P`=project number.

## Projects

```bash
gh project list --owner O --format json --jq '.projects[]|"\(.number) \(.title)"'
gh project view P --owner O --format json                     # .id is the project node ID (PVT_...)
gh project field-list P --owner O --format json               # field IDs + single-select option IDs
gh project item-list P --owner O --limit 200 --format json    # items: .id, .content.{number,repository,title}, .status
gh project create --owner O --title "Title"
gh project link P --owner O --repo O/R
gh project edit P --owner O --title "..." --description "..."
gh project close P --owner O
```

Projects linked to a repo:
```bash
gh api graphql -f query='query($o:String!,$r:String!){repository(owner:$o,name:$r){projectsV2(first:20){nodes{number title url closed}}}}' -f o=O -f r=R
```

## Issues

```bash
gh issue create -R O/R --title "..." --body-file /tmp/issue.md [--milestone "M1: ..."] [--label x] [--assignee @me]
gh issue view N -R O/R --json title,body,state,labels,milestone,assignees,projectItems,comments,url
gh issue list -R O/R --state open --search "keyword1 keyword2" --json number,title,labels,milestone --limit 30
gh issue edit N -R O/R [--title ..] [--body-file ..] [--milestone ..] [--remove-milestone] [--add-label ..] [--remove-label ..] [--add-assignee ..]
gh issue comment N -R O/R --body "..."
gh issue close N -R O/R --reason completed|"not planned" --comment "..."
gh issue reopen N -R O/R
gh label list -R O/R
```

Write the body to a temp file and pass it with `--body-file`. That avoids shell quoting problems with
backticks and `$`.

### Duplicate search

```bash
# repo, several keyword sets (GitHub search is AND across words)
gh issue list -R O/R --state open --search "embedding config in:title,body" --json number,title,url
# target project (may span repos): pull open items, then compare titles/bodies
gh project item-list P --owner O --limit 300 --format json \
  --jq '.items[]|select(.status!="Done")|"\(.content.repository)#\(.content.number) \(.title)"'
```

## Add to a project & set fields

```bash
item=$(gh project item-add P --owner O --url <issue-url> --format json --jq .id)
pid=$(gh project view P --owner O --format json --jq .id)
# field + option IDs from field-list, e.g. Status=Backlog, Priority=P1, Size=M
gh project item-edit --id "$item" --project-id "$pid" --field-id <FIELD_ID> --single-select-option-id <OPTION_ID>
gh project item-edit --id "$item" --project-id "$pid" --field-id <FIELD_ID> --date 2026-12-31     # date fields
gh project item-edit --id "$item" --project-id "$pid" --field-id <FIELD_ID> --number 3            # number fields
gh project item-delete P --owner O --id "$item"                                                     # remove from project
```

Item ID of an existing issue in project P:
```bash
gh project item-list P --owner O --limit 300 --format json --jq '.items[]|select(.content.number==N and .content.repository=="O/R")|.id'
```

## Milestones

```bash
gh api "repos/O/R/milestones?state=open" --jq '.[]|"\(.number) \(.title): \(.description)"'
gh api -X POST repos/O/R/milestones -f title="M3: ..." -f description="Exit criteria: ..." [-f due_on=2026-12-31T00:00:00Z]
gh api -X PATCH repos/O/R/milestones/<number> -f state=closed
```

## Sub-issues

```bash
child_id=$(gh api repos/O/R/issues/CHILD --jq .id)   # numeric id, not node_id
gh api -X POST repos/O/R/issues/PARENT/sub_issues -F sub_issue_id="$child_id"
```
