# DesktopPetAI / 乱码兽

**DesktopPetAI** 是一个 Windows 本地 AI 桌宠项目。

> 它不会截图，不读取聊天软件正文，不读取浏览器正文，不上传完整窗口标题。
> 它只使用脱敏后的前台应用分类、本地状态值和少量安全摘要。

---

## 快速下载与运行

> 不想装 Python？直接下载免安装发布包。

1. 前往 [GitHub Releases](https://github.com/qxsw1234/zhuocong/releases) 下载
   DesktopPetAI-v1.0.0-win64.zip
2. 解压到任意目录
3. 双击 DesktopPetAI.exe 启动

首次启动会自动弹出设置向导，可选择 fallback only 模式立即使用。

## 项目简介

「乱码兽」是一个透明、置顶、可拖拽的小怪物窗口，住在你的 Windows 桌面上。它会根据当前时间、你在做什么、自己的心情值，主动吐槽你。你可以和它聊天、喂它、摸它，它会慢慢长出自己的性格和记忆。

## 当前版本

**V1.0 正式发布版**

- 轻量皮肤系统
- 状态表情切换（madness / mood / hunger 联动）
- 双击摸摸头、拖拽反馈
- 轮回 / 消亡 / 重生系统
- 长期记忆成长
- 日记 / 周报 / 称号 / 成就系统
- V0.9 轮回系统（继续保留）
- 162/162 测试通过

## 功能亮点

-   **透明置顶桌宠窗口** — 永远浮在桌面上
-   **点击聊天** — 和桌宠实时对话（DeepSeek API）
-   **主动吐槽** — 根据你的活动自动吐槽
-   **DeepSeek API + 本地 fallback** — 有 API 用 AI，没 API 也不崩
-   **离线体验** — 开启 fallback only，完全本地使用
-   **状态系统** — 饥饿、心情、亲密、疯狂 4 维状态
-   **养成互动** — 喂它、摸摸头、安抚、惹它一下、睡觉、叫醒
-   **行为动作系统** — 跳、抖、转、冻、蹦等轻量动画
-   **日记系统** — 每日自动写日记，支持 Markdown / TXT 导出
-   **活动统计** — 查看今日聊天、互动、日记次数
-   **成就系统** — 31 个成就（8 个隐藏），自动解锁
-   **人格成长** — 性格会随时间变化（普通/中二/傲娇/冷战/发疯）
-   **长期记忆管理** — 自动生成摘要、去重、裁剪
-   **周报 / 观察报告** — 每周自动生成 activity 报告
-   **称号系统** — 15 个称号（3 个隐藏），按行为解锁
-   **轮回 / 消亡 / 重生** — 长期不互动会衰退、归档、重生
-   **记忆碎片** — 旧记忆归档为碎片，可通过小任务找回
-   **轻量皮肤系统** — 支持 emoji/image 皮肤，自动 fallback
-   **双击摸摸头** — 双击桌宠触发抚摸互动
-   **拖拽反馈** — 拖拽时表情变化，松手后恢复

## 截图 / 演示

> 截图待补充。请查看 `docs/screenshots/` 目录。

## 隐私说明

**核心原则：不上传本地用户数据、不截图、不读取聊天内容、不收集浏览器正文。**

详细的隐私说明请查看 [docs/privacy.md](docs/privacy.md)。

简要总结：

| 允许读取 | 不会读取 |
|---------|---------|
| 当前时间 | 屏幕截图 |
| 前台应用脱敏分类（coding/game/video 等） | 聊天软件正文 |
| 本地 SQLite 数据库 | 浏览器页面正文 |
| 本地 settings.json | 完整窗口标题 |
| 本地 assets/skins/ 皮肤资源 | 项目目录外文件 |

## 快速开始

### 环境要求

- Windows 10+
- **Python 3.10-3.12**（推荐）
- Git（可选）

> 注意：Python 3.14 可能有兼容性问题，推荐使用 3.10-3.12。

### 1️⃣ 安装依赖

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1
```

### 2️⃣ 配置 API（可选）

复制 `.env.example` 为 `.env`，填入 DeepSeek API Key：

```env
DEEPSEEK_API_KEY=your_api_key_here
```

> 如果不配置 API Key，应用会以 fallback only 模式运行，功能正常但聊天回复为预设内容。

### 3️⃣ 启动

**调试模式（推荐）**：
```powershell
.\start_pet_debug.bat
```

**普通模式**：
```powershell
.\start_pet.bat
```

## 配置 DeepSeek API

完整 `.env` 配置项：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| DEEPSEEK_API_KEY | (空) | DeepSeek API Key |
| DEEPSEEK_MODEL | deepseek-chat | 模型名称 |
| PET_NAME | 乱码兽 | 桌宠名称 |
| AUTO_COMMENT_INTERVAL_MS | 300000 | 主动吐槽间隔（毫秒） |
| DATABASE_PATH | data/pet.db | 数据库路径 |

## 无 API Key / Fallback Only 模式

V1.0 首次启动时默认选择 fallback only 模式，无需任何配置即可使用。

即使没有 API Key，桌宠的核心功能仍然可用：

-   所有养成互动（喂/摸/安抚/惹）
-   所有表情、皮肤、动画
-   日记系统（使用预设模板）
-   成就与称号
-   轮回与记忆碎片
-   长期记忆管理

只需在设置面板中开启"只使用本地 fallback"或在 `.env` 中留空 `DEEPSEEK_API_KEY`。

## 使用方式

- **左键拖拽**：移动桌宠位置
- **双击**：摸摸头
- **右键菜单**：聊天、吐槽、状态、日记、设置、养成互动、轮回、记忆碎片等
- **系统托盘**：右键托盘图标可快速访问主要功能
- **滚轮**：在桌宠窗口上滚动滚轮可改变透明度

## 功能模块

### 状态与养成

桌宠有 4 个核心状态值：
- **饥饿**：随时间增加，可通过"喂它"降低
- **心情**：受活动类型和互动影响
- **亲密**：通过聊天和互动增加，长时间不互动会降低
- **疯狂**：受游戏/视频活动影响，可通过安抚降低

### 人格系统

人格有 5 种模式，根据行为自动切换：
- normal → chuunibyou → tsundere → cold → crazy

人格影响吐槽风格和表情。

### 轮回系统

长期不互动（默认阈值：2/5/7/10 天）：
- quiet → fading → decaying → archived → reborn
- 旧记忆不删除，归档为记忆碎片
- 可通过小任务逐步解锁旧记忆

可在设置面板关闭轮回系统。

## 项目结构

```
DesktopPetAI/
├── main.py                 # 应用入口
├── pet_window.py           # 桌宠主窗口（菜单、托盘、聊天、行为）
├── settings_store.py       # 设置读写
├── state_manager.py        # 状态管理
├── memory_db.py            # SQLite 数据库
├── memory_policy.py        # 记忆策略引擎
├── memory_summarizer.py    # 记忆摘要生成
├── prompt_builder.py       # LLM prompt 构建
├── llm_client.py           # DeepSeek / fallback 请求
├── behavior_engine.py      # 行为决策引擎
├── action_manager.py       # 动作播放
├── personality_manager.py  # 人格成长
├── achievement_manager.py  # 成就系统
├── report_manager.py       # 报告系统
├── title_manager.py        # 称号系统
├── rebirth_manager.py      # 轮回系统
├── skin_manager.py         # 皮肤系统
├── activity_monitor.py     # 活动监控
├── fallback_lines.py       # 本地 fallback 回复
├── logger.py               # 日志
├── config.py               # .env 配置读取
├── .
├── ui/
│   ├── diary_dialog.py
│   ├── settings_dialog.py
│   ├── stats_dialog.py
│   ├── memory_dialog.py
│   ├── achievements_dialog.py
│   ├── personality_dialog.py
│   ├── rebirth_dialog.py
│   ├── memory_fragments_dialog.py
│   ├── skin_dialog.py
│   ├── report_dialog.py
│   └── __init__.py
├── scripts/
│   ├── migrate_db.py
│   ├── check_db.py
│   ├── check_settings.py
│   ├── check_privacy.py
│   ├── run_tests.ps1
│   ├── run_smoke_tests.ps1
│   └── install_or_update_env.ps1
├── tests/                  # 单元测试（162 个）
├── docs/
│   ├── privacy.md          # 隐私说明
│   ├── roadmap.md          # 路线图
│   ├── dev_guide.md        # 开发指南
│   ├── faq.md              # 常见问题
│   └── screenshots/        # 截图占位
├── assets/
│   ├── app.ico
│   └── skins/              # 皮肤 manifest
├── data/
│   └── .gitkeep
├── .env.example
├── .gitignore
├── LICENSE
├── CHANGELOG.md
└── requirements.txt
```

## 数据库说明

当前 schema 版本：**6**

| 表 | 说明 |
|----|------|
| pet_state | 桌宠状态（hunger/mood/intimacy/madness/personality） |
| chat_messages | 聊天记录 |
| interaction_events | 养成互动记录 |
| behavior_events | 行为事件 |
| long_term_memories | 长期记忆 |
| memory_fragments | 记忆碎片（V0.9） |
| pet_lives | 生命周期（V0.9） |
| rebirth_tasks | 找回任务（V0.9） |
| rebirth_events | 轮回事件（V0.9） |
| diaries / diary_entries | 日记 |
| proactive_comments | 主动吐槽 |
| activity_events | 活动采样 |
| reports | 观察报告（V0.8） |
| user_titles / title_history | 称号（V0.8） |
| achievements / achievement_progress | 成就（V0.5） |
| personality_profile / personality_events | 人格（V0.6） |
| schema_version | schema 版本管理 |

## 开发与测试

详细开发者文档请查看 [docs/dev_guide.md](docs/dev_guide.md)。

常用命令：

```powershell
# 安装依赖
powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1

# 运行全部单元测试
powershell -ExecutionPolicy Bypass -File .\scripts\run_tests.ps1

# 数据库迁移
.\.venv\Scripts\python.exe .\scripts\migrate_db.py

# 完整 smoke test（编译 + 迁移 + 检查 + 测试）
powershell -ExecutionPolicy Bypass -File .\scripts\run_smoke_tests.ps1

# 隐私检查
.\.venv\Scripts\python.exe .\scripts\check_privacy.py
```

## 常见问题

常见问题请查看 [docs/faq.md](docs/faq.md)。

## 路线图

已完成版本和后续计划请查看 [docs/roadmap.md](docs/roadmap.md)。

## 贡献方式

- 提交 Issue 报告 bug 或建议
- Fork 项目后提交 Pull Request
- 请确保提交前运行完整 smoke test

## License

MIT License。详见 [LICENSE](LICENSE) 文件。
