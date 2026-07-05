# CHANGELOG

## V1.0 正式发布版

- 新增 app_paths.py 统一路径管理（开发模式 + exe 模式兼容）
- 新增 Windows exe 打包脚本 scripts/build_exe.ps1
- 新增 scripts/clean_build.ps1 清理构建产物
- 新增 scripts/check_release_package.py 发布包检查
- 新增 ui/first_run_dialog.py 首次启动向导
- 新增 docs/release_guide.md 发布指南
- 新增 first_run_completed / setup_mode 设置项
- 新增 API Key 图形化配置入口（设置页面）
- 优化 fallback only 首次体验
- 优化打包环境下资源路径兼容性
- 优化错误提示友好化
- 发布包不包含 .env、数据库、日志、虚拟环境或缓存
- schema_version 保持 6，无新增数据库迁移
- 新增测试 16 个（总 178 个全部通过）
- 更新 check_privacy.py 扫描新增文件

## V0.9.0
## V0.10 外观与互动增强版
## V0.11 开源准备版

- 重构 README 为 GitHub 友好的项目说明
- 新增隐私说明文档 docs/privacy.md
- 新增路线图 docs/roadmap.md
- 新增开发指南 docs/dev_guide.md
- 新增 FAQ docs/faq.md
- 新增截图目录占位 docs/screenshots/
- 新增 LICENSE (MIT)
- 补充开源前 Git 检查流程
- 更新 check_privacy.py 纳入文档扫描
- 未新增数据库迁移，schema_version 保持 6

- 新增轻量皮肤系统 `skin_manager.py`
- 新增皮肤选择页面 `ui/skin_dialog.py`
- 新增默认 emoji 皮肤 `assets/skins/default/manifest.json`
- 支持 emoji / image 皮肤类型
- 支持皮肤 manifest 损坏、资源缺失时自动 emoji fallback
- 新增状态表情切换（madness / mood / hunger / 生命周期联动）
- 新增眨眼 / 待机动画
- 新增双击桌宠触发摸摸头
- 新增拖拽反馈，拖拽结束后自动恢复表情
- 新增外观设置项：skin_id / animations_enabled / interaction_effects_enabled / idle_animation_enabled
- 新增测试：tests/test_skin_manager.py、tests/test_skin_settings.py
- 测试数量提升到 162/162 passed
- smoke test / check_db / check_settings / check_privacy 均通过
- 数据库 schema_version 保持 6，未新增迁移

### Changed
- Updated README to reflect V0.10 changes.

### Added
- Added rebirth lifecycle system (normal → quiet → fading → decaying → archived → reborn).
- Added rebirth_manager.py with RebirthManager class.
- Added ui/rebirth_dialog.py (rebirth status/view UI).
- Added ui/memory_fragments_dialog.py (memory fragments view UI).
- Added pet_lives, memory_fragments, rebirth_tasks, rebirth_events tables.
- Added schema_version 6 migration.
- Added life_id and archive_reason columns to long_term_memories.
- Added get_last_interaction_time() and archive_old_memories() to MemoryDB.
- Added rebirth_enabled, decay_reminder_enabled, memory_archive_enabled, memory_recovery_tasks_enabled settings.
- Added rebirth settings UI in settings dialog.
- Added context menu and tray menu entries for rebirth status and memory fragments.
- Added lifecycle stage detection based on inactive days.
- Added memory fragment generation during archiving.
- Added recovery tasks for memory fragments.
- Added copy safety validation (no emotional blackmail keywords).
- Updated README to reflect V0.9 changes.

### Changed
- Database migration system upgraded to handle schema_version 5 → 6 transition.

## V0.8.0
### Added
- Added weekly observation reports.
- Added report_manager.py.
- Added title_manager.py.
- Added report dialog.
- Added reports, user_titles, and title_history tables.
- Added Markdown and TXT report export.
- Added diary Markdown and TXT export improvements.
- Added weekly and monthly diary export.
- Added title system (15 titles, 3 hidden).
- Added report and title tests.
- Added weekly_report_llm_enabled setting.
- Added first_weekly_report, first_title_unlocked, report_exported, diary_exported_md achievements.

### Changed
- Diary system now supports richer export formats.
- Reports use local privacy-safe statistics.
- Weekly reports can optionally use LLM polishing with sanitized summary data only.
- Stats and memory systems now provide safer inputs for reports.
- Schema version upgraded from 4 to 5.

### Fixed
- Reports and exports do not include API keys, full window titles, browser content, chat app content, full prompts, or raw private text.
- Report generation falls back locally when API key is missing, fallback-only mode is enabled, or LLM fails.

### Privacy
- Weekly reports use only local sanitized statistics.
- LLM report polishing never receives full window titles, browser content, chat app content, full diary text, full memory text, full personality seed, or secret traits.
- Exported reports contain only user-visible report content.

### Known Issues
- Rebirth system is planned for V0.9.
- Skin and animation system is planned for V0.10.
- Open-source preparation is planned for V0.11.
- Packaged exe release is planned for V1.0.

## V0.7.0
### Added
- Added memory management system.
- Added memory_policy.py.
- Added memory dialog (ui/memory_dialog.py).
- Added memory pinning, archiving, deletion, clearing, and export (Markdown/TXT).
- Added memory_enabled setting.
- Added long-term memory deduplication and trimming.
- Added memory metadata fields (pinned, archived, source_type, metadata_json).
- Added memory management tests (test_memory_policy, test_memory_dialog_data, test_memory_migrations).
- Added BEHAVIOR_EVENT_TYPES entries for memory events.

### Changed
- Prompt building now reads only a small set of high-value active memories.
- Long-term memory generation now goes through privacy-safe MemoryPolicy checks.
- Stats dialog now shows memory summary (total, active, pinned, archived, status).
- Settings dialog has memory_enabled toggle.
- Smoke tests validate memory schema and settings.
- schema_version upgraded from 3 to 4.

### Fixed
- Long-term memories no longer grow without limits.
- Duplicate memories are deduplicated or skipped on creation.
- Pinned memories are protected from automatic cleanup.
- Archived memories are excluded from prompts by default.

### Privacy
- Memory management runs fully locally.
- Memory exports contain only stored short summaries.
- Memory metadata does not store full window titles, browser content, chat app content, API keys, full prompts, or raw private text.

### Known Issues
- Weekly report and title system are planned for V0.8.
- Rebirth system is planned for V0.9.
- Skin and animation system is planned for V0.10.
- Open-source preparation is planned for V0.11.

## V0.6.0
### Added
- Added personality growth system.
- Added personality_profile table.
- Added personality seed, speech style, favorite app category, hated app category, and secret trait.
- Added long-term personality traits: sarcasm, chuunibyou, clinginess, coldness, kindness, and chaos.
- Added personality dialog.
- Added personality growth rules based on interactions, activity categories, LLM results, and achievement unlocks.
- Added personality context for prompts.
- Added personality manager tests.

### Changed
- Prompt building now includes a privacy-safe personality summary.
- User interactions can now slowly shape the pet's long-term personality.
- Smoke tests now validate personality tables and profile ranges.

### Fixed
- Personality values are clamped to 0-100.
- Personality seed is not regenerated after restart.
- Personality system failures do not break chat, diary, fallback, or achievement flows.

### Privacy
- Personality system runs fully locally.
- Prompts do not include full personality seed or raw secret traits.
- Personality events do not store full window titles, browser content, chat app content, API keys, or raw private text.

### Known Issues
- Full memory management UI is planned for V0.7.
- Weekly report and title system are planned for V0.8.
- Rebirth system is planned for V0.9.
- Skin and animation system is planned for V0.10.

## V0.5.0
### Added
- Added achievement system.
- Added visible achievements and hidden achievements.
- Added achievement unlock bubbles.
- Added achievements dialog.
- Added achievements and achievement_progress tables.
- Added achievement_unlocked behavior events.
- Added achievement manager tests.
### Changed
- Smoke tests now validate achievement tables and definitions.
- Behavior events can now record achievement unlocks.
- Right-click and tray menus now include achievements.
### Fixed
- Achievement unlocks are deduplicated and persisted.
- Hidden achievements remain masked before unlock.
- Achievement checks do not require API access.
### Privacy
- Achievement system runs fully locally.
- Achievement metadata does not store full window titles, browser content, chat app content, API keys, or raw private text.
### Known Issues
- Personality growth is planned for V0.6.
- Full memory management UI is planned for V0.7.
- Weekly report and title system are planned for V0.8.
- Rebirth system is planned for V0.9.

## V0.4.0
### Added
- Added LLMResult structured return object.
- Added behavior_events.event_type.
- Added lightweight database migration system.
- Added schema_version table.
- Added minimal unit tests.
- Added manual migration script.
- Added test runner script.

### Changed
- LLMClient now returns structured results instead of plain strings.
- Behavior decisions now use structured LLM result fields.
- Smoke tests now include migration and unit tests.
- Long-term memory reads now prefer limited high-value memories.

### Fixed
- Removed fragile string-based API error detection.
- Improved compatibility with old V0.3.x databases.
- Improved behavior event consistency.

### Privacy
- LLMResult does not store API keys, full prompts, full window titles, or privacy-sensitive raw text.
- Database migration preserves existing local data.
- Long-term memory remains local and privacy-filtered.

### Known Issues
- Achievement system is planned for V0.5.
- Personality growth is planned for V0.6.
- Full memory management UI is planned for V0.7.
- Rebirth system is planned for V0.9.

## V0.3.1
### Added
- Added smoke test runner.
- Added database check script.
- Added settings check script.
- Added privacy boundary check script.
- Added standardized log files.

### Changed
- Unified README test commands to use .venv Python.
- Improved fallback-only and no-key stability.
- Improved settings save-and-apply flow.

### Fixed
- Fixed potential API calls when fallback-only mode is enabled.
- Fixed potential settings that required restart to apply.
- Fixed missing or inconsistent diagnostic logs.

### Privacy
- Smoke tests now check for obvious privacy boundary regressions.
- Logs must not include API keys, full window titles, screenshots, browser content, or chat app content.

### Known Issues
- V0.3.1 smoke tests are lightweight and do not replace full GUI manual testing.
- behavior_events still uses the V0.3 schema; formal event_type is planned for V0.4.
