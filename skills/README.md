# skills

这个目录是我本地 Claude Code 个人 skill（`~/.claude/skills/`）的**备份**。

- 这里只是存档，Claude Code **不会**从这个目录加载 skill（项目级 skill 要放在 `.claude/skills/`，个人 skill 在 `~/.claude/skills/`）。
- 修改 skill 时，以 `~/.claude/skills/` 为准；改完后重新复制到这里同步备份。

## 包含的 skill

| Skill | 用途 |
| --- | --- |
| `gh-issues` | 创建、查看、编辑、关闭 GitHub issue 和 GitHub Projects (v2)，支持 GitHub Enterprise |
| `plan` | 打印最新缓存的 plan 文件路径和内容 |
| `worktree` | 为当前会话创建/进入 git worktree，列出或退出并清理 worktree |
| `write-intent` | 把一个改动想法整理成 `intent.md`（问题、期望结果、影响范围、约束、待解决问题） |
| `write-spec` | 把已确认的 `intent.md` 转成 `spec.md`（可测试的需求 + 设计） |
| `write-plan` | 根据 `spec.md` 和 `intent.md` 写出 `plan.md`（改动文件、工作顺序、风险、测试） |

`write-intent` → `write-spec` → `write-plan` 是一套连续的流程：想法 → 需求与设计 → 实施计划。

## 恢复 / 同步

```bash
# 从本地备份到这里
cp -R ~/.claude/skills/. skills/

# 从这里恢复到本地
cp -R skills/. ~/.claude/skills/   # 注意：会把 README.md 也复制过去，可之后删掉
```
