# claude_start

## 项目概述

Claude Code 工作空间配置项目，用于管理 AI 辅助开发的 skills、commands、权限等配置。

此项目位于 monorepo `d:\AICoding\` 内，同级还有：
- `finance_cli/` — 个人记账 Web 应用（Python Streamlit + SQLite）
- `hello_world/` — Node.js HTTP 示例服务（端口 3000）

## 项目结构

```
.claude/
├── settings.local.json   # 权限与配置
├── commands/
│   └── date.md           # /date 命令：查询当天日期
└── skills/
    └── react-component/  # 自定义 skill：生成 React 组件文件集
        ├── SKILL.md
        ├── scripts/
        │   └── validate.js
        └── resources/
            └── template/
                └── component.tsx.tpl
.claudeignore             # Claude 忽略规则
claude.md                 # 本文件
```

当前项目**尚无源代码、框架配置或 package.json**，仅包含 Claude Code 配置文件。

## 权限配置

`.claude/settings.local.json` 中的权限设置：
- **允许**：Read、Write、Bash(npm *)、Bash(git *)、Bash(node *)
- **拒绝**：Bash(rm -rf *)
- **autoCompactThreshold**：80K tokens

## .claudeignore

Claude 不读取以下内容：
- `node_modules/`、`.next/`、`dist/`
- `*.log`
- `.env`

## 可用 Skills 和 Commands

- `/date` — 查询当天日期，格式 `yyyy-MM-dd 星期几`
- **react-component** — 根据组件名称和功能描述生成 React 组件文件集（详见 `.claude/skills/react-component/SKILL.md`）

## 注意事项

- `.claude/settings.local.json` 已在 `.gitignore` 中，不提交
- `.env` 不提交（包含敏感信息）
- 所有新功能或代码变更先创建 Git 分支再开发
