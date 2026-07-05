# 隐私说明

## 概述

DesktopPetAI / 乱码兽 是一个本地优先的 Windows AI 桌宠项目。项目的核心设计原则是：

**不上传本地用户数据。不截图。不读取聊天内容。不收集浏览器正文。**

---
## 允许读取的内容
以下内容会被程序读取：

| 内容 | 用途 |
|------|------|
| 当前系统时间 | 状态计算、日记时间戳 |
| 当前前台应用进程名 | 脱敏活动分类（coding/document/game/video/social 等） |
| 当前前台窗口标题的本地脱敏分类 | 仅"coding/document/game/video/social/unknown"这些类别，**不是完整标题** |
| 本地 SQLite 数据库 | 存储聊天记录、状态、记忆、日记、成就、轮回等全部项目数据 |
| 本地 settings.json | 用户配置 |
| 本地 assets/skins/ 皮肤资源 | 显示皮肤外观 |

---
## 不会读取或上传的内容
以下内容程序**不会读取**：

- 屏幕截图
- 聊天软件正文
- 浏览器页面正文
- 完整窗口标题
- 项目目录之外的文件内容
- .env 文件内容（仅通过 python-dotenv 加载到内存供 API 调用使用）

以下内容程序**不会上传**：

- API Key（仅用于本地调用 DeepSeek API）
- 数据库原始文件
- 日志文件
- 完整 personality_seed
- secret_trait
- 隐私原文记忆（memory_summarizer 只生成安全摘要）

---
## 发送给 LLM 的内容限制
当使用 DeepSeek API 时，发送到远程的内容仅限于以下脱敏字段：

- `time`：当前时间
- `app_category`：脱敏应用分类（coding/document/game/video/social/unknown）
- `idle_minutes`：距离上次互动分钟数
- `pet_state`：{hunger, mood, intimacy, madness, personality} 数值
- `recent_events_summary`：最近事件短摘要
- `long_term_memories`：少量高价值记忆的安全摘要（最多 5 条，每条不超 80 字）
- `personality_profile`：人格档案的安全摘要（不包含完整 seed 或 secret_trait）

不会上传：

- 完整 personality_seed
- secret_trait
- archived memories
- locked memory_fragments
- 完整窗口标题
- 聊天软件正文
- 浏览器正文

---
## 本地数据存储位置

所有数据保存在项目目录下的以下文件：

| 文件 | 内容 |
|------|------|
| data/pet.db | 全部 SQLite 数据（聊天、状态、记忆、日记、成就、轮回等） |
| data/settings.json | 用户设置（桌面宠名称、透明度、开关等） |
| logs/app.log | 应用运行日志 |
| logs/behavior.log | 行为决策日志 |
| logs/error.log | 错误日志 |

**这些文件默认不应提交到 Git（.gitignore 已配置）。**

用户可以删除 data/pet.db 来完全重置桌宠状态（所有数据将丢失）。
