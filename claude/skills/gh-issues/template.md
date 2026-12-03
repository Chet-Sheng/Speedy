# Issue body templates

Modelled on the NovoScholar project issues (novonordisk.ghe.com/orgs/novonordisk/projects/488),
e.g. novo-scholar#11 and #12. Use the bold section headers below and drop any section that would be
empty. Don't copy these guidance lines into the issue.

## Default: intent-driven issue

```markdown
**Goal**
<One short paragraph: what should be true afterwards, and why it matters. Include the problem as it
exists today, e.g. "Today X lives only in Y, and nothing records Z.">

**Indicative approach**
- <Optional. Carries real knowledge only: a constraint, prior art, a known pitfall, an
  interface it must agree with. 1–4 bullets.>

Design and implementation are up to the developer.

**Done when**
<Observable outcome(s). One sentence, or numbered ACs if there are several:>
1. **<Short label>.** <Checkable statement.>
2. **<Short label>.** <Checkable statement.>

Out of scope: <what this issue explicitly does not cover>.

Related: #<n> (<how it relates>), owner/repo#<n>
```

### Example (novo-scholar#11)

```markdown
**Goal**
Make Step 2 (embedding generation on HPC) configs managed and traceable. Today the settings that
determine the embeddings (model and revision, prompts, dtype, ...) live only in local TOML files on
the HPC node, outside git, and nothing records which config a run actually used.

**Indicative approach**
- Keep the output-defining settings in the repo, keyed by `config_spec_id` and reviewed through PRs.
  Operational settings (workers, claim sizes, paths) can stay in local TOML
- Record each run in an Iceberg table, e.g. run ID, `config_spec_id`, git commit, the resolved
  config, status and timestamps
- Make `config_spec_id` consistent with Steps 3/4, which currently default to a different ID

Design and implementation are up to the developer.

**Done when**
For embeddings written after rollout, we can find the config and code version that produced them.
No backfill of existing runs or data.

Out of scope: Steps 0/1/1.5/3/4, whose config already comes from Pulumi and code in git.

Related: #1
```

## Small / mechanical task (or the author explicitly wants steps)

```markdown
<One line: what and why.>

- [ ] <step>
- [ ] <step>

Done when: <observable check>.
```

## Checkpoint / roadmap issue

Use this for a tracking issue that mirrors a milestone, labelled `roadmap:checkpoint` if that label exists.

```markdown
<One-sentence exit criteria, same as the milestone description.>
```
Attach the work as sub-issues instead of listing it in the body.
