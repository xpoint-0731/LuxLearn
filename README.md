# 知光 LuxLearn v0.2

这一版只更新界面和文件结构。笔记市场沿用原来的发布、搜索、互换和模拟订单。资料库、试卷收纳、分类建议、资料出题、资料答疑及 AI 设置暂未接入，不接收资料或 API Key。原版笔记练习仍可从「练习与答疑」打开。

## 本地运行

需要 Python 3.11 或以上版本。进入本目录后执行：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

打开 `http://127.0.0.1:3000`。不登录也能查看工作台、功能入口与笔记市场。发布或购买需登录。购买不扣真实费用。

## 目录

- `frontend/index.html`：页面结构。
- `frontend/css/`：原版样式和知光主题。
- `frontend/js/`：公共请求、市场、账户、工作台及原版模块。
- `frontend/assets/`：Logo、标签页图标和棱镜插图。`frontend/icons.svg` 是页面图标集。
- `backend/app.py`：FastAPI 和原有业务接口。
- `backend/storage.py`：沿用原版 JSON 字段的数据读写。没有迁移到 SQLite。
- `storage/`：默认数据目录，存放 `data.json` 和 `uploads/`。`data.example.json` 只是空样例。

## 给服务器维护者

1. 备份旧版 `data.json`、`uploads/` 和部署配置。不要用空样例覆盖线上数据。
2. 把 `v0.2` 放在新目录里，安装依赖。先指向备份的副本试运行，再切换正式服务。
3. 二选一：将旧版 `data.json` 和 `uploads/` 放进新版的 `storage/`；或设置 `LUX_STORAGE_DIR` 指向已有数据目录。如上传文件另放，设置 `LUX_UPLOAD_DIR`。不要让旧版和新版同时写同一份 JSON。
4. `HOST` 默认 `127.0.0.1`，`PORT` 默认 `3000`。按服务器现有反代和进程配置启动，首页与 `/assets/`、`/api/`、`/up/` 应通过同一站点访问。如果沿用短信配置，将现有配置放在新版根目录或继续用环境变量。
5. 更新后检查旧笔记和图片是否显示，用测试账号走一遍发布和模拟购买。若要回退，停止新版，再切回旧版与对应的数据备份。

这是课堂演示版。未补旧版服务端权限控制，未做真实支付、付费正文锁定或生产安全加固。不要对外收款，也不要当成能存放敏感资料的正式服务。
