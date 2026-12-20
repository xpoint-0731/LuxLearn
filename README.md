# 知光 LuxLearn v0.5.0「折光」｜本地试用版

大学生学习与笔记交易平台。基于 `f8edd49` 合流，保留 v0.3.5 的打卡、旧版练习和市场。目录名 `v0.3` 是历史路径，不是运行版本。当前不是线上发行版。

## 立即试用

Windows 双击 `start.cmd`，Linux 用 `bash start.sh`。Python 3.11+，本地实测 3.13。首次需要联网安装 `requirements.txt`。已有环境也可运行 `.venv\Scripts\python.exe main.py --no-open`，访问 http://127.0.0.1:3000/ 。用昵称和密码注册，收好一次性显示的恢复码。不要使用真实手机号或真实交易信息。

默认不配置模型也能练习。工作台 → 练习与答疑 → 导数与连续性（免费示例）→ 生成练习。资料库支持按行粘贴、文字 PDF、原文定位、整理稿版本、关联知识点、Markdown 与 JSON 导出。市场只公开简介和卖家选定的公开图片。个人资料须主动发布并确认授权。支付、余额和铜板均为模拟。

**数据**：默认在 `storage/luxlearn.sqlite3` 新建库；不会自动把 `data.json` 当作当前数据。旧 JSON、图片和组员源码请原样保留。旧用户首次升级前阅读迁移步骤。`LUX_STORAGE_DIR` 及 `LUX_UPLOAD_DIR` 可以改为独立的绝对路径。不要在同一个目录交替运行旧服务和新服务。

- [答辩演示、API 与 LuxLink](docs/GUIDE.md)
- [模型、迁移、Caddy / systemd、备份和回退](docs/DEPLOY.md)
- [验收记录和已知限制](docs/TEST.md) · [两版合流](docs/MERGE.md) · [更新日志](CHANGELOG.md) · [协作约定](CONTRIBUTING.md)

自动测试：安装 `requirements-dev.txt` 后运行 `python -m unittest discover -s tests`，使用模拟模型和独立临时数据库。不要把真实凭据放进仓库、前端、截图或测试样例。
