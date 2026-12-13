# 模块分工与提交顺序

组长负责公共架构、目录与房源、接口协议、测试设施和合并审查。重构合入上游 main 后，A、B 可同时开工。A 与 B 为分工代号，认领时请在对应 Issue 留下 GitHub 用户名。

| 负责 | 任务 | 建议分支 |
| --- | --- | --- |
| 组长 | [#1 [服务] 限定静态资源的可访问目录](https://github.com/jiejjjjj/haofang-selection-system/issues/1) | `refactor/core-architecture` |
| A | [#2 [预约] 修复房源详情跳转后未正确预选房源](https://github.com/jiejjjjj/haofang-selection-system/issues/2) | `fix/appointment-preselect` |
| B | [#3 [评估] 首次进入时显示权重，并让评分与当前设置一致](https://github.com/jiejjjjj/haofang-selection-system/issues/3) | `fix/evaluation-weights` |
| 组长 | [#4 [接口] 为房源列表统一校验分页参数](https://github.com/jiejjjjj/haofang-selection-system/issues/4) | `refactor/core-architecture` |
| A | [#5 [预约] 校验房源、看房时间和重复预约](https://github.com/jiejjjjj/haofang-selection-system/issues/5) | `fix/appointment-validation` |
| B | [#6 [对比] 选择变化时使旧报告失效，并正确清空分享链接中的选择](https://github.com/jiejjjjj/haofang-selection-system/issues/6) | `fix/comparison-state` |
| A | [#7 [预约] 约束状态流转并同步前后台可用操作](https://github.com/jiejjjjj/haofang-selection-system/issues/7) | `feat/appointment-state` |
| A | [#8 [收藏] 标明失效房源并限制预约入口](https://github.com/jiejjjjj/haofang-selection-system/issues/8) | `feat/favorite-availability` |
| A | [#9 [预约] 在状态筛选基础上增加日期与姓名查询](https://github.com/jiejjjjj/haofang-selection-system/issues/9) | `feat/appointment-query` |
| A | [#10 [测试] 补齐预约和收藏跨流程回归](https://github.com/jiejjjjj/haofang-selection-system/issues/10) | `test/booking-regression` |
| B | [#11 [评估] 明确自定义权重的归一化规则与错误提示](https://github.com/jiejjjjj/haofang-selection-system/issues/11) | `feat/weight-contract` |
| B | [#12 [对比] 补充分维度差距及并列说明](https://github.com/jiejjjjj/haofang-selection-system/issues/12) | `feat/comparison-dimensions` |
| B | [#13 [推荐] 将推荐理由与用户偏好和实际分项得分对应](https://github.com/jiejjjjj/haofang-selection-system/issues/13) | `feat/advisor-reasons` |
| B | [#14 [测试] 建立评估、对比和推荐的一致性回归用例](https://github.com/jiejjjjj/haofang-selection-system/issues/14) | `test/decision-regression` |

## 开发顺序

- A 负责预约与收藏。先完成 #2 和 #5，再做 #7、#8、#9，最后用 #10 验证跨流程一致性。主要改动位于 pages/appointments.js、pages/favorites.js、appointment_service.py 和 favorite_service.py。后台操作与前台共用预约逻辑。
- B 负责评估、对比和推荐。先完成 #3 和 #6，再做 #11、#12、#13，最后用 #14 检查评估、推荐和导出。主要改动位于 pages/evaluation.js、pages/comparison.js、pages/advisor.js、evaluation_service.py 和 algorithms。
- 修改公共状态、房源详情或接口字段前，在对应 Issue 列出影响范围。A 复核 B 的对比与导出，B 复核 A 的预约和收藏，组长检查公共接口与完整测试。

每人每项任务独立提交，合并后再从最新 main 切出下一条分支。以实际提交、验证结果及 Review 记录说明个人贡献。
