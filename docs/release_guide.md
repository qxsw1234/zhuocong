# DesktopPetAI 发布指南

## 版本

当前版本：**V1.0 正式发布版**

## 构建 exe

`powershell
# 完整构建（清理 → 测试 → 打包 → 检查）
powershell -ExecutionPolicy Bypass -File .\scriptsuild_exe.ps1
`

构建完成后：
- EXE: dist/DesktopPetAI.exe
- ZIP: 
elease/DesktopPetAI-v1.0.0-win64.zip

## 清理构建产物

`powershell
powershell -ExecutionPolicy Bypass -File .\scripts\clean_build.ps1
`

## 发布前检查

`powershell
# 检查发布包
.\.venv\Scripts\python.exe .\scripts\check_release_package.py --dist-dir .\dist --zip release\DesktopPetAI-v1.0.0-win64.zip
`

## 发布包结构

`
DesktopPetAI-v1.0.0-win64/
├── DesktopPetAI.exe
├── LICENSE
├── .env.example
├── assets/
│   └── skins/
│       └── default/
│           └── manifest.json
└── docs/
    ├── privacy.md
    └── faq.md
`

## GitHub Release 填写建议

1. **版本号**: V1.0.0
2. **标题**: DesktopPetAI V1.0 正式发布版
3. **附件**: 上传 
elease/DesktopPetAI-v1.0.0-win64.zip

## 常见打包问题

### PyInstaller 找不到模块

`powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
`

### 资源文件打包后找不到

确保 --add-data 参数包含了所有资源目录（assets、docs、.env.example、LICENSE）。

### exe 启动后闪退

1. 在命令行中运行 exe 查看错误输出
2. 检查 logs/ 目录下的日志文件
3. 确保所有 --hidden-import 已包含
