# claude

这个目录是我本地 Claude Code 个人配置（`~/.claude/`）的**备份**，结构与 `~/.claude/` 一一对应：

| 这里 | 本地 | 内容 |
| --- | --- | --- |
| `skills/` | `~/.claude/skills/` | 个人 skill |
| `rules/` | `~/.claude/rules/` | 个人规则，对本机所有项目生效 |

- 这里只是存档，Claude Code **不会**从这个目录加载任何东西（项目级配置要放在项目的 `.claude/` 下）。
- 修改时以 `~/.claude/` 为准；改完后重新复制到这里同步备份。

## Skills

| Skill | 用途 |
| --- | --- |
| `gh-issues` | 创建、查看、编辑、关闭 GitHub issue 和 GitHub Projects (v2)，支持 GitHub Enterprise |
| `plan` | 打印最新缓存的 plan 文件路径和内容 |
| `worktree` | 为当前会话创建/进入 git worktree，列出或退出并清理 worktree |
| `write-intent` | 把一个改动想法整理成 `intent.md`（问题、期望结果、影响范围、约束、待解决问题） |
| `write-spec` | 把已确认的 `intent.md` 转成 `spec.md`（可测试的需求 + 设计） |
| `write-plan` | 根据 `spec.md` 和 `intent.md` 写出 `plan.md`（改动文件、工作顺序、风险、测试） |
| `format-markdown` | 把没有格式或格式丢失的文字整理成 markdown，一个字都不改；自带校验脚本 `check_text.py`（支持中文） |
| `tidy-code-docs` | 按 `rules/python-style.md` 清理注释、docstring 和 pydantic Field description，只做不改变行为的修改 |

`write-intent` → `write-spec` → `write-plan` 是一套连续的流程：想法 → 需求与设计 → 实施计划。
需求编号（`R#`、`D#`、`C#`）只留在这些文档里，不进代码。

## Rules

| Rule | 何时加载 | 内容 |
| --- | --- | --- |
| `python-style.md` | 读或改 `**/*.py` 时 | Field description 只写不直观的字段；Google style 精简 docstring；注释只写 why；代码中不引用 spec、plan、需求编号；逻辑写进代码而不是注释 |

`tidy-code-docs` 会读取 `~/.claude/rules/python-style.md`，两者要一起恢复。

## 恢复 / 同步

```bash
# 从本地备份到这里
cp -R ~/.claude/skills/. claude/skills/
cp -R ~/.claude/rules/. claude/rules/

# 从这里恢复到本地
mkdir -p ~/.claude/skills ~/.claude/rules
cp -R claude/skills/. ~/.claude/skills/
cp -R claude/rules/. ~/.claude/rules/
```
