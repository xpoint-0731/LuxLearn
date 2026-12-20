# 运维手册 · 未执行线上操作

## AI 与费用

个人联调只在仓库外保存 `API.txt`，按授权仅向官方发送合成资料，不随交付包发出。普通启动脚本不会读取该文件。服务器由管理员独立设置 `DEEPSEEK_KEY`，不要把值写进 Git、前端或命令参数。模型 `deepseek-flash`，默认关闭思考，简答评语和复杂追问使用 low。普通 20 秒，长请求 60 秒，网络异常不重试。状态页仅代表最近一次请求，不是永久健康保证。计费口径上线前须重新核对 https://api-docs.deepseek.com/zh-cn/quick_start/pricing/ 。

`calls` 表费率按百万分之一元记账，输入 2、输出 8，按传输字节加安全余量预留，使用量不确定保留预留值。同一数据库累计预算 1 元，0.80 元后停止请求，不按账号或日期重置。不要用多个实例或更换数据库绕过预算。真实扣款以官方账单为准。仅后端管理员查询 `SELECT model,status,elapsed,tin,tout,fee FROM calls;`。不记录 Key 和完整请求。

## 从旧版迁移

先停止写入，完整备份旧代码、JSON、上传目录、环境与服务单元。每个来源指定一个全新的空目录，禁止将两份来源直接覆盖合并。先用副本演练：

```sh
export LUX_STORAGE_DIR=/srv/notes/data-v05-new
.venv/bin/python -m backend.storage /srv/notes/legacy/data.json
```

PowerShell 对应 `$env:LUX_STORAGE_DIR='E:\LuxLearnData\v05-new'` 和 `.venv\Scripts\python.exe -m backend.storage '旧 JSON 的绝对路径'`。同一文件可重跑，核对输出的迁移前后数量、抽查账号和资料所有者、交易、图片。旧上传文件须另行复制到新存储的 uploads 目录，保持文件名。若两边存在同名账号、相同 ID 或不同余额，先由团队核账，不自动覆盖。备份新版时停服务后复制整个数据目录，包含 SQLite、WAL、SHM、private、uploads。数据库备份与私有 PDF 不应放在静态目录。

## 服务器管理员后续操作

仅示例，未连接或修改服务器。域名 A/AAAA 记录须指向正确主机；检查 80/443 占用、云防火墙、备案和证书签发条件。先在独立目录建虚拟环境安装 requirements.txt，创建低权限用户 notes，确保只有它能写数据目录。用 `deploy/notes.service` 对照原服务单元；环境文件 `/etc/luxlearn.env` 限制管理员读取。示例参见 deploy/env.example。配置 Caddy 前先在本地回环检查 `/api/v1/ai/status`。Caddy 只反代应用，不设置静态文件根目录。HTTPS 生效后才开启 LUX_HTTPS=1，HTTP 本机测试勿开。

```sh
systemd-analyze verify /etc/systemd/system/notes.service
caddy validate --config /etc/caddy/Caddyfile
```

维护窗口内经组员批准再重载 systemd、切换 notes、重载 Caddy。检查 HTTP 到 HTTPS 跳转、证书链、登录 cookie、匿名市场、PDF、交易。不要开放后端端口。失败则停止新写入，保留新目录，切回旧服务单元、原环境和对应旧数据副本，恢复原反代；切换后新增订单须单独核对，禁止用旧备份直接覆盖新库。
