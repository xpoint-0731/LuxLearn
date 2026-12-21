# v0.5.1 本地测试指南

## 快速启动

- 普通本地站：`.venv\Scripts\python.exe main.py --no-open`，默认 `http://127.0.0.1:3000/`，使用当前 `storage`。
- 隔离演示站：`.venv\Scripts\python.exe demo.py --no-open`，固定 `http://127.0.0.1:32787/`，只监听本机并使用 `storage/dev-meter`。
- 隔离 AI 演示：双击 `start-demo-ai.cmd`。它只读取项目上级的 `API.txt`，不把 Key 写入项目或数据库；每次请求仍需前端勾选授权。

## 模拟账号和数据

演示启动器第一次运行后生成三个账号：`小满同学`、`林间学长`、`星野同学`。口令在 `storage/dev-meter/classroom.txt`，不要提交此文件。三人拥有不同的私人资料，市场有高数、电商、库存、统计、分段函数和保本线 6 个模拟学习包；售卖、互换、购买和资料副本均为演示数据。

## 验收命令

```powershell
.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests
.venv\Scripts\python.exe -B -m ruff check --select F backend demo.py tests
.venv\Scripts\python.exe -B -X utf8 tests/classroom_browser.py
$env:LUX_TEST_PORT='32786'; node tests/browser.cjs
```

`tests/classroom_browser.py` 自带临时站，需要 Python Playwright 和 Edge。运行 `tests/browser.cjs` 前，在另一窗口设置 `PORT=32786`、全新临时 `LUX_STORAGE_DIR`、清空 `DEEPSEEK_KEY`，启动 `main.py --no-open`，并确保 Node 可加载 Playwright；不要把 `tests/browser.cjs` 指向个人主库或演示站，否则会写入测试记录。

## AI 验收

- 未配置 Key：状态为“未配置”，助手显示“未勾选授权，仅在本地处理”或“当前服务未配置 DeepSeek，未发送”。
- 超时、认证失败、余额不足、预算不足：不自动重试，不把失败伪装为成功；本地提示继续可用。
- 本轮真实联调仅使用合成高数材料；之前累计估算约 ¥0.0107，仍低于 ¥0.80 停止新增非必要测试阈值。该数值是内部保守估算，不等同官方账单。

## 已实际验证

- Python 单元回归：30 项通过（原 23 项和新增 7 项）。新增测试覆盖 3 名演示用户、6 个学习包、2100 组题型/参数组合、三档答案样例、模型题筛选、超时和局部整理。
- Edge：320、375、390、430、768、1024、1440 像素；浅色、深色、简洁、减少动态效果共 28 组；快速切页和铜板购刷新返回通过，`deep link OK 0 issues`。
- 390 px 独立站通过：昵称登录、模拟支付、买家阅读、未配置时助手提示和关闭重开、交卷到变式、样例 PDF 第 2 页高亮、深色 Logo 路径及减少动效优先。
- DeepSeek 合成联调：低思考追问和 3 道结构化题通过引用核对。题目格式及引用检查不等于数学正确性证明。

## 尚未验证

真实手机触控、线上 HTTPS、Linux systemd、组员服务器、外部桌面 AI 客户端和真实支付没有标记为通过。

---

以下是上版历史记录，非本轮验收结论。

# v0.5.0 本地验收记录 · 2026-12-20

执行与自查：Astra / Codex。Windows、Python 3.13、Edge 无头模式。没有独立人工审查，未改动服务器。版本状态：可本地试用，不是生产上线签字。

## 已实际执行

- `python -m unittest discover -s tests`：23/23 通过，包括旧版 14 条、新增 9 条。新增覆盖合成旧数据两种结构、幂等迁移、昵称注册退出及登录、会话隔离、模拟支付重放、冻结版本、双向互换、铜板兑换去重、无文字层 PDF 拒绝、合成 PDF 文字坐标/页图与权限、交卷幂等、变式、掌握度边界、MCP 范围与撤销、无 Key / 超时 / 预算阈值 / 无效引用回退。未用真实用户数据做迁移。
- Edge：模拟账号粘贴五行原文 → 本地整理 → 保存版本 → 练习交卷 → 知识光谱节点 → 定位原文 → 确认授权并发布。另一独立账号在 390 px 宽模拟购买 → 进入资料库 → 阅读。最初直接点小单选框出现 `locator.check: Timeout 4000ms exceeded.` 和 `<label class="lx-opt">…</label> intercepts pointer events`；改点整行 label 并断言选中后通过。未单独确认每台设备上小圆点中心的命中情况。
- `tests/browser.cjs`：320、375、390、430、768、1024、1440 px，浅色、深色、简洁、减少动态效果共 28 组，快速连续切页，检查当前导航、页面激活和横向溢出；390 px 另测商品详情刷新及返回。无捕获的页面异常及 HTTP 错误。非逐像素截图验收；不能替代真机触控、软键盘、横屏和动效中间帧检查。复跑需在独立数据目录启动本机端口 32785（可用 LUX_TEST_PORT 修改），配好 Node Playwright 与 Edge，执行 `node tests/browser.cjs`，会创建合成账号和商品。
- LuxLink 子进程：stdio 初始化、列出 8 项工具、以临时授权访问 demo 五个知识点的进度、撤销后拒绝，实测通过；未接真实第三方 AI 桌面客户端。
- 个人 DeepSeek 真调用仅一次：合成导数定义，deepseek-flash 非思考，响应 568 ms，105 输入 / 46 输出 Token，结构和原文核验通过。按适配器 2/8 元每百万 Token 估算 ¥0.000578，非实扣账单。没有发送私人资料。其他模型任务未做付费实测。隔离试用服务不加载个人 Key，显示未配置属正常。
- `node --check`、Python 未定义名称检查、`pip check`、Git 差异检查通过。测试环境出现非阻断提示：`StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.`

## 尚未验收或仍需打磨

- 未实际部署 HTTPS、Linux、真实手机、外部桌面 AI、生产并发和真实历史数据恢复。未全链实测 DeepSeek low、长文和公式准确率。PDF 以提取行定位，非任意字形精确匹配；长篇请分段，扫描件、旋转页不支持，公式需人工检查。
- 本地练习偏原文填空和判断，变式可能改为其他题型，错因按题型给出可能方向，不能视为确诊。章节通过资料的章节字段选择，不是自动识别整本教材的多级范围。整理会替换当前版本的知识点和整理稿，旧稿保留；知识点改 ID 后旧作答不自动合并。旧版和新版练习入口、错题历史分开。
- 组员源码缺少实际商品图片，当前统一使用本地文具示意图。增强动效已做导航、图标、抽屉、光谱等基础反馈，但钱包飞入、逐图标独立变形及棱镜完成动画未全部实现。旧版部分页面仍保留原有表情符号。助手采用有限指令匹配，不执行模型脚本。
- 兼容层仍读取旧业务快照；并发写入可能返回 409，需刷新后重试。账号与支付为课程演示用途，真实上线前需独立复核账号恢复、短信、上传隔离、限流和全站隐私权限。不要直接投入生产。
