# 知光 LuxLearn v0.5.2「折光」组员更新说明

> 适用分支：`feature/v0.5`  · 版本：`0.5.2`  · 本次分支提交以 GitHub `feature/v0.5` 页面显示的最新提交为准
>
> 本文是给服务器维护者的更新手册。只更新代码和配置，不把个人 `API.txt`、SQLite 数据库、上传资料或虚拟环境上传到 GitHub。

## 从 v0.3.5 或组员旧服务器版升级，有哪些变化？

| 模块 | 更新内容 |
| --- | --- |
| 资料库与交易 | 支持粘贴文字、文字层 PDF、分段整理和版本记录。发布学习包后，模拟购买或互换可获得独立资料副本。 |
| 练习与复习 | 新增免费导数示例、应用题、知识光谱、原文定位、错题重做和变式验证。简答批改详见下节。 |
| AI 与联动 | 统一 DeepSeek 调用与失败提示。助手回复在抽屉顶部；LuxLink 支持本地只读授权。 |
| 手机与外观 | 修复铜板购高亮、深色 Logo，增加主题切换、答题和学习反馈动效，可在设置中关闭。 |
| 后端 | 改用 SQLite、服务器会话和权限检查。前端与后端要一起升级，不能只替换 index.html。 |

**旧包 `srcpkg/data.json` 与新版数据库不是同一种格式。** 以下步骤按实际线上数据选择；不要用群里旧源码包的数据、开发机示例库或演示账号替换线上数据。

## v0.5.2 重点修复

### 1. 主观题交卷后没有 DeepSeek 评语

旧流程中，出题页面的授权框和交卷页面的授权框不是同一个状态。用户在出题前勾选授权后，试卷重绘会生成一个新的未勾选框，导致交卷接口收到 `consent=false`，主观题只显示“请自查”，没有调用 DeepSeek。

v0.5.2 已改为：

- 出题页明确说明授权范围和可能产生的两次模型费用。
- 选中简答题时，可授权 DeepSeek 出题，并在交卷时发送本组简答题、作答和评分依据。
- 交卷页再次显示批改开关，用户可以在提交前取消。
- 交卷按钮会显示“交卷并请 DeepSeek 批改”或“交卷 · 简答自查”。
- 评语显示在对应题目的作答下方，并标注“简答评语供参考，不计入正确率和掌握度”。

### 2. AI 返回格式不稳定导致评语静默丢失

批改请求现在使用 `Q0`、`Q1` 等稳定题目标识，不依赖模型按顺序返回；后端会校验返回键、兼容字符串/对象评语，并拒绝错位编号，避免把一题的评语贴到另一题。

### 3. 模型超时或部分返回后的补救

交卷会先保存作答、错题记录、打卡和奖励，再执行 AI 批改。因此模型失败不会丢失答卷，也不会因为重试重复发放铜板。

新增：

- `简答记录` 页面。
- 已交卷但没有评语的题目可手动“请 DeepSeek 补评本题”。
- 交卷结果页可一次补评本组尚未批改的简答题。
- 补评接口：`POST /api/v1/practice/{pid}/grade`。
- 历史记录补评：`POST /api/v1/practice/history/grade`，请求体需要 `attemptId` 和 `consent: true`。
- 补评会校验当前登录用户所有权，不会重新计分、打卡或奖励。
- 同一答卷的批改请求有短时租约保护，避免并发重复扣费。

## 服务器更新步骤（Linux / systemd 示例）

本地已跑过 34 项自动化测试、Edge 演示流程及合成简答联调。未在组员服务器执行操作，以下路径、服务名、运行用户和端口均需管理员核实。原服务若不是 systemd 管理，请按原启动方式停服、备份、切换和回退。

### 1. 准备独立目录，旧站先保持运行

用 `systemctl cat notes.service` 在本机核对旧版的启动命令、目录和环境文件，不要将可能包含凭据的输出发群。示例假定已有低权限运行用户 `notes`，Python 3.11+，支持 venv，系统装有 unzip。用有 sudo 权限的管理员逐段执行，任一步报错都先停下。以下操作不要覆盖任何现有目录。

```sh
# 在压缩包和同名 .sha256 文件所在目录执行；校验成功才继续
sha256sum -c LuxLearn-v0.5.2-server.zip.sha256
R=/srv/notes/releases/v0.5.2
sudo mkdir -p /srv/notes/releases
sudo mkdir "$R"             # 已存在则改用新目录，勿覆盖
sudo unzip -n LuxLearn-v0.5.2-server.zip -d "$R"
cat "$R/BUILD.txt"
APP="$R/app"
sudo install -d -m 0750 -o notes -g notes "$APP/.venv"
cd "$APP"
sudo -u notes python3 -m venv .venv
sudo -u notes .venv/bin/python -m pip install -r requirements.txt
sudo -u notes .venv/bin/python -m pip check
```

也可以只用 Git：`git clone --single-branch --branch feature/v0.5 https://github.com/xpoint-0731/LuxLearn.git /新的空目录/app`。核对 `git rev-parse HEAD` 与交付提交一致，再按上方步骤创建虚拟环境。不要在旧站执行强制重置或覆盖本地改动。

### 2. 停止写入，留存可回退副本

进入维护窗口，暂停上传、交易和交卷，停止所有写入进程。若旧单元确为 `notes.service`，执行 `sudo systemctl stop notes.service`，确认已停止。把旧代码、实际数据目录、外置上传目录、环境文件、服务单元与 drop-in、反代配置备份到**非公开、仅管理员可读**的位置。备份要保留权限，核对文件数量与大小。不要在未核实路径、备份和可恢复性前继续。

```sh
B=/srv/backups/luxlearn/$(date +%Y%m%d-%H%M%S)
sudo install -d -m 0700 "$B"
# 将下列路径替换为现场真实路径，分别复制；外置上传和配置同样处理
sudo cp -a /实际路径/旧代码 "$B/app"
sudo cp -a /实际路径/旧数据目录 "$B/data"
```

### 3. 数据处理：只选一种

**A. 线上仍是 JSON（包括旧单文件版）。** 将停写后的最新 JSON 以只读副本提供给 `notes`，确保父目录可访问。使用全新的空目录，首次启动新版前先导入，不要先访问网站建库。

```sh
cd "$APP"
D=/srv/notes/data-v052
sudo mkdir "$D"            # 若已存在，停止并另选空目录
sudo chown notes:notes "$D"
sudo chmod 700 "$D"
sudo -u notes env LUX_STORAGE_DIR="$D" LUX_UPLOAD_DIR="$D/uploads" \
  .venv/bin/python -m backend.storage /实际路径/停写后的副本/data.json
# 若有旧上传，保持相对路径和文件名；源目录必须允许 notes 读取
sudo -u notes cp -R /实际路径/旧上传副本/. "$D/uploads/"
```

迁移输出的每个 `[导入前, 导入后]` 应一致。再抽查原账号、余额、订单、笔记、资料和图片。两份不同来源不能直接混入同一个库。迁移失败时保留现场，不要把空库上线。

**B. 已运行 v0.5.x SQLite。** 不再导入 JSON。停服后把完整数据目录复制到一个不存在的新路径，例如 `sudo cp -a /实际路径/旧数据目录 /srv/notes/data-v052`，包含 `luxlearn.sqlite3`、可能存在的 WAL/SHM、`private`、`uploads`；若上传目录外置，则另复制并配置。确认 `notes` 可读写新副本。首次启动自动补建 `grading` 表，无需手工改表、清库或重置用户。

**C. 全新空站。** 只在确认无需保留任何旧数据时，创建一个归 `notes` 的空数据目录，由程序首次启动初始化。不要运行 `demo.py`。

### 4. 配置并切换服务

沿用服务器自己的密钥，不使用开发机 `API.txt`。参照 `deploy/env.example` 创建新的 `/etc/luxlearn-v052.env`，仅 root 可读（0600），保留旧环境文件。目录要与上一步完全一致。示例：

```ini
HOST=127.0.0.1
PORT=3000
LUX_STORAGE_DIR=/srv/notes/data-v052
LUX_UPLOAD_DIR=/srv/notes/data-v052/uploads
LUX_HTTPS=0
LUX_BUILD=v0.5.2
DEEPSEEK_KEY=
```

- 公网使用 HTTPS 且已验证证书和反代时，设 `LUX_HTTPS=1`；`0` 只用于本机 HTTP 验收。不要对外暴露 3000 端口。已在用 Nginx 等反代时不要再启动 Caddy 抢占端口。
- `LUX_BUILD` 可改为 `BUILD.txt` 的短提交号。密钥留空时本地练习仍可用。**当前是联调预算**：同一数据库累计估算达到 ¥0.80 时停止新调用，单次预留后不得超过 ¥1，不按天重置。上线前团队另定预算，不要清表绕过限制。
- `deploy/notes.service` 是模板。若未使用 `/srv/notes/current`，请把 `WorkingDirectory`、`ExecStart` 和 `EnvironmentFile` 全部改为实际路径。以下示例使用新单元 `luxlearn-v052.service`，保持旧单元不变，两者不得同时监听同一端口。系统中若已有同名新单元，先检查，不要覆盖。

```sh
cd "$APP"
sed -e "s|/srv/notes/current|$APP|g" -e 's|/etc/luxlearn.env|/etc/luxlearn-v052.env|' \
  deploy/notes.service | sudo tee /etc/systemd/system/luxlearn-v052.service >/dev/null
sudo systemd-analyze verify /etc/systemd/system/luxlearn-v052.service
sudo systemctl daemon-reload
sudo systemctl start luxlearn-v052.service
sudo systemctl status luxlearn-v052.service --no-pager
curl -fsS http://127.0.0.1:3000/api/v1/ai/status
curl -fsS http://127.0.0.1:3000/openapi.json | .venv/bin/python -c 'import json,sys; d=json.load(sys.stdin); assert d["info"]["version"]=="0.5.2" and "/api/v1/practice/{pid}/grade" in d["paths"]; print("v0.5.2 OK")'
```

### 5. 验收后再开放写入

1. 确认能用旧账号重新登录，核对笔记、余额、订单、上传图片、私人资料权限。刷新浏览器，设置页显示 v0.5.2。若为空站，优先检查数据路径与 JSON 迁移，不要继续交易。
2. 用测试账号、合成资料出简答题，先取消授权检查自查，再到「简答记录」补评。配置模型后再验证一次授权交卷与逐题评语。状态为「待验证」不代表已经成功调用。
3. 在测试环境检查 PDF 原文定位、模拟购买交付、五标签导航及深色模式。通过实际反代检查 HTTPS、登录和上传。详细步骤见 `docs/GUIDE.md`、`docs/TEST.md`。
4. 确认通过后再按原启动策略切换开机自启；新旧单元不要同时启用。记录切换时间、提交号及备份位置，再结束维护。

### 6. 回退

若验收失败，停止 `luxlearn-v052.service`，保留新数据目录，恢复原反向代理、旧环境、旧单元及其原自启状态，启动原服务并验证登录和数据。若已经产生新订单、余额变更或新资料，先暂停写入并逐笔核对，不要直接拿旧备份覆盖新库。详见 `docs/DEPLOY.md`。
