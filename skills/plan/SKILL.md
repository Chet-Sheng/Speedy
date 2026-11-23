---
name: plan
description: Print the path and content of the latest cached plan file
disable-model-invocation: true
allowed-tools: Bash(ls *) Bash(find *) Read
---

Find the most recently modified `.md` file in `~/.claude/plans/` and display its full path and content.

Steps:
1. Run: `ls -t ~/.claude/plans/*.md 2>/dev/null | head -1` to find the latest plan file by modification time.
2. Print the full path.
3. Read and display the file contents.
