# Windows 11 实时翻译助手（免 Python 构建）

本仓库用于构建 Windows 11 x64 免 Python 运行版。GitHub Actions 会在 Windows 构建机上生成程序目录并上传为 Artifact。

## 构建
1. 打开仓库的 Actions 页面。
2. 选择 **Build Windows EXE**。
3. 点击 **Run workflow**。
4. 构建成功后，在运行详情页底部下载 Artifact：`Windows11-Translator-Windows-x64`。
5. 解压后运行 `实时翻译助手.exe`。

## 使用
- 首次启动会下载 faster-whisper 的 small 模型，需要联网和较多磁盘空间。
- 语音识别在本机执行；在线翻译需要网络；程序不包含语音播报功能。
- 支持捕获默认 Windows 播放设备的系统声音，翻译成简体中文并显示。
- 当前为文件夹分发（onedir），整个文件夹需一起保留；无需安装 Python。

## 重要说明
免费网页翻译/语音服务的可用性可能变化。程序不是逐字同传，按短音频片段识别后翻译，会有延迟。