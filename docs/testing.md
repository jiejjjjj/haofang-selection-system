# 重构回归记录

基线为上游 0855ce8。全部操作使用演示数据。自动化测试通过临时仓储避免修改默认数据。

## 自动化

从仓库根目录执行 `python -m unittest discover -s tests -v`。原版通过 62 项，重构版在 Windows 的 Python 3.11.13、3.12.13、3.14.8 下各通过 68 项。另通过 Node 加载前端模块依赖图。GitHub 工作流另设 3.10 和 3.14 两项，线上结果以对应提交的 Checks 为准。

tests/test_http.py 使用回环地址和随机端口，验证全部 25 个业务路由、无效请求、重新打开仓储以及以下边界。

| 检查 | 结果 |
| --- | --- |
| 临时目录中的首页、JS、CSS、SVG | HTTP 200 |
| 访问临时前端目录外的测试文件 | HTTP 403 |
| 缺失文件 | HTTP 404 |
| 缺省分页 | 第 1 页，每页 12 条 |
| 第 2 页，每页 7 条 | 返回 7 条，总数与页数一致 |
| 空、零、负、小数、非数字或重复分页参数 | HTTP 400，含可读提示 |

在 Windows 调用启动系统.bat。测试钩子接收自动打开浏览器的 URL，检查 8760 端口首页及 /api/health 后自动停止服务。实际页面交互另用 Edge 无头模式完成。

## 界面对照

Edge 视口为 1440×960 和 390×844。用同一份数据、固定浏览器时间，隐藏首页实时耗时 #rankTime，关闭动画后按深链逐页抓取完整页面。首页、楼盘房源、在线选房、评估、顾问、对比、预约、收藏、后台共 18 组 PNG 逐字节一致。窄屏验证是浏览器模拟，未在实体手机上测试。

| 场景 | 基线 | 重构后 |
| --- | --- | --- |
| 桌面首页 | [原图](ui-check/before1440-home.png) | [原图](ui-check/after1440-home.png) |
| 窄屏房源列表 | [原图](ui-check/before390-projects.png) | [原图](ui-check/after390-projects.png) |

## 浏览器交互复测

1. 进入楼盘房源，选择在售、总价升序，检查返回项及排序，翻到第二页。从详情收藏，打开收藏列表。
2. 从在线选房点击房间，在弹层检查六维评分。进入评估页，恢复默认权重并查看评分。进入顾问页确认出现推荐卡片。
3. 在对比页选择两个户型，确认生成对比表。
4. 在预约页手动选择在售房源并提交测试资料。在后台确认预约，刷新后检查状态仍为已确认。

以上流程通过，重构后未捕获页面异常或请求错误。测试没有替代 #3 的首次权重初始化和 #6 的旧报告清理验收（属评估/对比组范围）。

## 预约与收藏回归（#2 #5 #7 #8 #9 #10）

测试文件：`tests/test_appointments.py`（提交校验、状态流转、组合查询、跨流程回归与默认数据隔离）、`tests/test_favorites.py`（多 owner 收藏、失效识别与取消）、`tests/test_http.py`（新增 `/api/appointments` 查询 HTTP 用例）。全部业务用例通过 `Repository.at` 使用临时目录，不触碰默认演示数据。

```text
python -m unittest discover -s tests
Ran 89 tests in 7.166s  -> OK   （连续第二次：Ran 89 tests in 7.323s -> OK）
```

| 覆盖点 | 用例 |
| --- | --- |
| #5 成功预约（在售 + 未来时间）、非在售/不存在房源、非法日期/过去时间/空时间、重复预约（取消后可重约） | TestAppointmentCreateValidation |
| #7 合法迁移落盘与新通知、待确认/已确认的取消分支、非法迁移 400 且记录通知不变、未知状态 | TestAppointmentTransitions |
| #9 状态/日期/姓名（去空白子串）单条件、三条件组合、空结果、清空恢复倒序、非法日期 400 | TestAppointmentQuery、test_http.test_appointment_queries |
| #10 创建→确认→完成、创建→取消、创建→确认→取消，重新打开仓储校验状态与通知；默认数据隔离 | TestBookingFlowRegression、TestDefaultDataIsolation |
| #8 失效房源状态同步、多 owner 各自收藏/取消互不影响 | tests/test_favorites.py |

### 浏览器验证（#2 慢加载预选、#10 超过 200 条与重复运行）

命令：`node scripts/verify_booking_ui.mjs`。脚本复制 `backend/data` 到临时目录并让一套已收藏房源变为「已认购」，启动临时服务；Edge 无头模式经 CDP 驱动，通过 `Network.emulateNetworkConditions` 注入 400ms 延迟（实测页面请求 `/api/health` 403ms）。连续运行两次均为 **37/37 项通过**，默认数据 6 个 JSON 的 SHA-256 前后一致（`sha256sum -c` 全部 OK）。

| 场景 | 验证结果 |
| --- | --- |
| 前 200 在售列表之外房源（U00210702）从详情点击预约 | 点击后 60ms 选项数为 0（旧 `setTimeout 60ms` 场景）；约 0.9s 后自动选中，下拉共 202 项，提示「已为您预选房源」 |
| 用户切换到其他在售房源 | 可正常切换（U00110101） |
| 目标不可预约 / 不存在 | 显示「该房源当前状态为『已认购』，暂不可预约…」/「目标房源不存在或已下架…」，均不误选 |
| 预约表单成功与拒绝 | 合法提交记录 14→15 且列表显示待确认与通知；过去时间、非在售房源、重复提交、空时间均显示原因且记录数不变；按提示改回在售房源后可提交成功 |
| 前后台状态与按钮 | 待确认仅「确认预约/取消预约」（后台「确认/取消/删除」）；已确认「标记完成/取消预约」（后台「完成/取消/删除」）；已完成/已取消无状态按钮（后台仅删除）；非法迁移返回 400，刷新页面状态保持 |
| 收藏页失效房源 | 失效卡片显示「已认购，暂不可预约看房」并禁用预约按钮，其余 4 条在售收藏仍可预约；详情弹层同样禁用并说明原因；取消该收藏后重新打开列表仅剩 4 条且均可用 |
| 预约记录查询 | 页面按日期（2 条）、日期+姓名（1 条）、状态+日期+姓名（1 条）筛选正确；无匹配显示提示；清空条件恢复全部记录且最新记录在首位 |

## 系统验收与 HTTP 基线（#21）

### 复现

在仓库根目录运行。Python 使用标准库。浏览器脚本需要 Node.js 22 以上、Edge 和可由 Node 加载的 `playwright-core`。已有 Chrome 可设置 `BROWSER_CHANNEL=chrome`。PowerShell 可将依赖装在忽略目录下。

```powershell
npm install --prefix output/browser --no-save playwright-core
$env:NODE_PATH = (Resolve-Path output/browser/node_modules).Path
python -B -m unittest discover -s tests -q
node scripts/verify_system.cjs
python -B -m scripts.benchmark_http
```

主流程与性能测试每次通过 `Repository.at` 在临时目录初始化固定种子，监听 127.0.0.1 随机端口，退出时清理。操作记录及实际下载的报告保存在 `output/playwright/system/`。失败返回非零退出码，保留失败步骤。排查时记录分支、复现步骤、实际与期望结果并关联对应缺陷。

下列扩展用例各自依赖相应功能分支。拦截旧响应，等后发请求完成再放行，并检查最终页面。主流程可直接在 #22 合入后的 main 上配合本 PR 运行。

| 依赖 | 命令 | 验证内容 |
| --- | --- | --- |
| #16 | `node scripts/verify_system.cjs home` | 首页、后台与概览各状态计数，排行乱序、空列表、失败重试及刷新 |
| #17 | `node scripts/verify_system.cjs projects` | 延迟户型及列表响应，检查楼盘、有效和失效筛选项、翻页、详情返回、重置 |
| #19 | `node scripts/verify_system.cjs grid` | 楼栋乱序、逐格房号与状态、统计、详情 ID、无楼栋及失败清空 |
| #10 | `node scripts/verify_booking_ui.mjs` | 使用本地已有的演示数据副本运行，首次检出请先启动演示服务生成数据，再停服 |

### 本次运行记录

上游基线为 `0775484`，本地合并测试范围为 #16 至 #21。Windows 11 10.0.26300、Python 3.14.8、Node.js 26.10.0、Edge 159.0.4402.78，窗口 1440 × 960。97 项 Python 测试、#10 的 37 项浏览器检查和上表三个扩展用例均通过。默认数据经 #10 检查六个文件逐字节一致。

1. 筛选在售房源并按总价升序，在 P003-B1 网格定位 303 室。房源 U00310303 的列表、详情、收藏和预约预选 ID 相同。
2. 提交预约 A0015，后台确认后刷新，核对页面状态和接口中同一条记录均为已确认。
3. 核对 L001 默认评估为 91.4 分。选两个户型，下载文本报告并与接口的两项排名、得分及报告正文比对。推荐第一项跳转到 U00411202。
4. 成功响应逐步检查 ok、success、code、message、data。错误响应的 error 与 message 一致性由 tests/test_http.py 验证。

#14 尚未合入。本次验证覆盖现有评估、对比和推荐流程。请在 #14 合入后复跑全量测试、主流程和组员提供的一致性测试，再确认最终验收。

### 性能基线

4 个楼盘、10 栋、20 个户型、780 套房、14 条预约、5 条收藏。本机单客户端复用 HTTP 连接，两个接口各预热 5 次，随后各串行采样 50 次。从发请求到读完响应体计时，不含 JSON 解析和页面绘制。P95 取升序第 48 项。[原始样本](http-baseline.json)仅供相同环境回归比较。

| 请求 | 中位数 | P95 |
| --- | ---: | ---: |
| GET /api/units?page=1&page_size=20 | 20.92 ms | 27.52 ms |
| POST /api/advisor/recommend，空偏好，前 5 项 | 56.83 ms | 71.73 ms |

## 评估、对比与推荐一致性回归（#3 #6 #11 #12 #13 #14）

测试文件：`tests/test_decision_flow.py`（权重契约与归一化精度、分维度差值与并列说明、固定样本独立复算与推荐理由对齐、跨接口 HTTP 一致性）、`scripts/verify_decision_ui.mjs`（Edge 无头浏览器 CDP 端到端回归，使用临时目录隔离数据）。

```text
python -B -m unittest discover -s tests -v
Ran 110 tests in 10.862s -> OK

node scripts/verify_decision_ui.mjs
SUMMARY: 10/10 passed
```

| 覆盖点 | 用例 / 验证结果 |
| --- | --- |
| #11 默认权重、部分维度默认补齐、归一化总和误差 `< 0.00001`、逐维复算、负值/全零/未知键返回 400 | `TestWeightContract`、`TestDecisionHttpConsistency.test_compare_weight_validation_and_recalculation` |
| #12 两套/四套户型同权重对比、各维度差值与领先户型（全并列与部分并列列出全部领先者）、单户型重评 | `TestComparisonGapsAndTies`、`verify_decision_ui.mjs` |
| #13 每套推荐含至少两项主要贡献与一项相对不足（引用实际预算/面积/朝向）、改偏好不改户型质量分、空状态 | `TestAdvisorRationaleAndRegression`、`TestDecisionHttpConsistency.test_advisor_http_reasons_and_empty` |
| #14 单评与对比默认权重分项及总分一致、固定样本独立复算与并列稳定顺序 | `TestDecisionHttpConsistency.test_single_evaluate_matches_compare_default_weights`、`TestAdvisorRationaleAndRegression` |
| #3 首次进入评估页显示 6 项权重滑块与归一化提示，改采光权重为 50% 应用（91.4→89.5）后切换户型再切回仍为 50%/89.5，恢复默认还原为 24%/91.4 | `verify_decision_ui.mjs`（4/4 通过） |
| #6 分享链接 `#compare=L001,L002` 移除一项后旧报告清空且导出禁用；清空后刷新 URL 保持 `#compare` 且选择为空；重选 `L004,L006` 导出 TXT 仅含新户型与分维度差距 | `verify_decision_ui.mjs`（4/4 通过） |
| #13 浏览器端推荐卡片展示匹配依据与需权衡条件，极低预算触发空状态提示 | `verify_decision_ui.mjs`（2/2 通过） |
