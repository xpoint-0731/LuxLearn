# 答辩演示与接口

## 本地路径

当前代码目录是 `E:\Project\class\LuxLearn\app`，不是历史 `v0.3` 目录。普通站与隔离演示站不要同时使用同一端口或同一数据库。

## 演示账号

运行 `demo.py` 后使用昵称 `小满同学`、`林间学长`、`星野同学`。口令在 `storage/dev-meter/classroom.txt`，由首次运行生成并被 `.gitignore` 忽略。模拟账号不植入正式库。

## 演示主线

1. 登录 `小满同学`，打开免费导数示例，先生成本地题，再故意答错一题。
2. 点击原文依据、错因提示、知识光谱节点、重做和变式验证。
3. 打开“问助手”：不授权先看本地提示；授权后回复在抽屉顶部的问题记录区，不在发送按钮下方猜回复位置。
4. 用市场学习包走一次模拟购买，再进入买家资料库阅读和练习。
5. 用深色 Logo、太阳/月牙图标、关闭增强动效和五标签快速切换做 UI 展示。

其余 API、LuxLink、PDF 文字层限制和部署流程见 [DEPLOY.md](DEPLOY.md)、[TEST.md](TEST.md)。

## 简答批改与补评

1. 打开 AI 演示站，进入「练习中心 → 自主练习」，选 3 道简答题。勾选 DeepSeek 后生成练习，交卷按钮应显示「交卷并请 DeepSeek 批改」。也可以用本地题库，交卷前只开启批改。
2. 交卷后先看批改数量，再看每题「你的答案」下方的「DeepSeek 评语」。简答题不计入客观正确率和知识光谱掌握度。
3. 若之前已交卷、未授权或模型超时，打开「简答记录」，展开未批改的题目，确认「请 DeepSeek 补评本题」。同组未批改的题也可在交卷结果页一次补评。不会自动重试，也不会重新计分。

## 导入、发布与错题演示


1. 两个不同的浏览器配置文件分别注册 A、B，不能只开同一浏览器的两个标签。A 在「资料库」上传带文字层的高数 PDF（≤10 MB，≤300 页），或粘贴下方五行。PDF 会在服务器提取文字并保存，检查公式与分页。扫描件、旋转页及加密文档需要先处理。
2. 点整理，选起止段落，检查范围。确认愿意发送的文字再勾选 DeepSeek；不勾选则本地摘录。核对标题、课程、引用、章节、例题和上级关系，再保存新版本。点知识点查看原文。在手机上用原文、整理稿、知识点页签。
3. 点发布学习包。检查全部原文、整理稿、补充、例题、知识点与引用，不要把个人信息写进交付内容。确认分享权限，填公开简介和售价。发布时锁定版本；成交时从该版本给买家生成独立副本，不转移卖家进度。B 从市场打开并模拟购买，回到资料库阅读、练习。互换由对方确认。旧市场商品有可靠素材时转为只读学习资料。
4. B 选 5 题，答错一道判断题。交卷后查看原文和错因提示。进入知识光谱，点节点查看历史；最近五次有效作答中，0 次未学习，1–2 次练习不足，至少 3 次且最近答对且正确率 ≥80% 才逐步掌握，否则待复习。答错一次不会立刻变为待复习。自查不计分。
5. 错题本 → 原文依据，查看对应 PDF 页和行框，或文字段落。再回错题本点追问、变式验证，正确后查看已验证状态和光谱。历史错误保留。无可靠模型时使用规则题，不能保证始终生成足量同题型的变式。
6. 顶部棱镜打开助手，试「查看错题」「我哪里薄弱」「一周复习」，确认后保存任务。外观与 AI → 授权 LuxLink。演示手机底部五个标签、铜板购商品详情、刷新、返回、切换昼夜及关闭增强动效。铜板最多抵 40%，余额来自模拟销售。

```text
导数定义：导数是函数在某点的瞬时变化率。
连续性：函数在某点可导，则函数在该点连续，反之不一定成立。
幂函数求导：正整数 n 对应的幂函数 x^n 的导数为 n x^(n-1)。
乘积法则：两个可导函数乘积的导数等于各自求导后与另一个函数乘积之和。
反例：绝对值函数在原点连续，但左右导数分别为 -1 和 1，因此不可导。
```

## 开发者接口

本地 `/docs` 和 `/openapi.json`。除状态、公开市场等外，使用同源登录后的 HttpOnly Cookie，不能靠更换 uid 切换账号。下列路径以 `/api/v1` 为前缀：

- GET/POST `/materials`；POST `/materials/pdf` multipart 字段 file；GET/PATCH `/materials/{mid}`，编辑携带当前 version，历史读 `?v=1`。POST `/materials/{mid}/organize` 示例 `{"start":1,"end":5,"consent":false}`，返回待确认草稿。GET `/materials/{mid}/export?format=md` 或 `json`。GET `/sources/{mid}?page=1` 返回页图，去掉页码获取原 PDF。
- GET `/knowledge/{mid}`、`/review`。POST `/practice` 示例 `{"mid":"demo","count":5,"level":1,"kinds":["判断","单选"],"consent":false}`；变式 `{"mid":"demo","retry":1,"variant":true}` 其中 retry 使用自己的作答 ID。POST `/practice/{id}/submit` 示例 `{"answers":{"0":"正确"}}`，需答完所有题；重复交卷返回首次结果。
- GET `/ai/status`；POST `/assistant` 传 question、materialId、source、consent；GET/POST `/tasks`。发布沿用 `/api/notes`，附 materialId、version、share:true；交易仍需人工确认。

## LuxLink

仅适用于本机后端。勾选资料签发凭据，一次只显示一个，24 小时失效，新授权使旧凭据失效，可随时撤销。将以下配置中的路径替换为本机绝对路径，在可信 MCP 客户端的私有环境设置 `LUX_LINK_TOKEN`，不要提交凭据。外部客户端将能读取所选原文和作答，请只选允许分享的资料。

```json
{"mcpServers":{"LuxLink":{"command":"E:/Project/class/LuxLearn/app/.venv/Scripts/python.exe","args":["E:/Project/class/LuxLearn/app/luxlink.py"],"env":{"LUX_PORT":"32787"}}}}
```

`search_notes` 用 query 查标题；`get_note`、`get_knowledge_points`、`get_wrong_questions`、`get_learning_progress`、`get_weak_points` 传 id；`get_source_excerpt` 另传 source；`get_daily_tasks` 不传参数。客户端经本地 HTTP 接口查询，不读取数据库，不接收模型 Key。已被客户端读出的历史内容无法通过撤销收回。
