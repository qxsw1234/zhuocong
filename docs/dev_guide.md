# 开发指南

## 环境要求

- Windows 10 或更高版本
- Python 3.10-3.12（**推荐**）
- Git

### 为什么不推荐 Python 3.14？

部分 Python 3.14 环境下可能出现 `annotationlib` 导入兼容性问题，导致 PySide6 或 OpenAI SDK 无法正确加载。

建议使用 Python 3.10、3.11 或 3.12。

---
## 安装依赖

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1
```

该脚本会自动创建虚拟环境（.venv/）并安装 requirements.txt 中的所有依赖。

如果虚拟环境损坏，重新运行上面的命令即可。

---
## .env 配置

复制 `.env.example` 为 `.env`，填入 DeepSeek API Key：

```env
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_MODEL=deepseek-chat
PET_NAME=\u4e71\u7801\u517d
AUTO_COMMENT_INTERVAL_MS=300000
DATABASE_PATH=data/pet.db
```

如果不配置 API Key，应用会以 fallback only 模式运行，使用本地内置回复。

---

## 启动方式

### 调试模式（推荐）

```powershell
.\start_pet_debug.bat
```

这会启动桌宠窗口并保留控制台输出，方便查看日志。

### 普通模式

```powershell
.\start_pet.bat
```

这会启动桌宠窗口但不显示控制台。

### 直接启动

```powershell
. \.venv\Scripts\python.exe main.py
```

---

## 运行测试

### 单元测试

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_tests.ps1
```

### 数据库迁移测试

```powershell
. \.venv\Scripts\python.exe .\scripts\migrate_db.py
```

### 完整 smoke test

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_smoke_tests.ps1
```

smoke test 包含：编译检查、数据库迁移、数据库检查、设置检查、隐私边界检查、单元测试。

### 单独运行隐私检查

```powershell
. \.venv\Scripts\python.exe .\scripts\check_privacy.py
```

---

## Git 提交前检查清单

提交前请确认以下内容不被追踪：

```powershell
git status
git ls-files .venv
git ls-files data
git ls-files logs
git ls-files | Select-String "__pycache__|\.pyc$"
```

不应被追踪的文件：

- .venv/
- .venv.broken-*/
- data/*.db
- data/*.db.*
- data/settings.json
- logs/
- __pycache__/
- *.pyc
- .env

---

## 常见开发问题

**Q: PySide6 安装失败怎么办？**

尝试手动安装：`pip install PySide6`。如果下载超时，可以尝试国内的 PyPI 镜像。

**Q: DeepSeek API 返回 content 为空怎么办？**

检查 API Key 是否正确、余额是否充足。如果 API 正常但仍返回空，可尝试更换模型。

**Q: 启动后窗口不显示怎么办？**

检查系统托盘区域，桌宠可能最小化到托盘。如果是首次启动，检查 data/pet.db 是否已创建。
