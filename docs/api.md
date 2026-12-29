# HTTP 接口约定

默认地址为 `http://127.0.0.1:8760`，下表所有路径均以 `/api` 开头。写请求使用 UTF-8 JSON 对象，最大 1 MiB。查询参数同名只能传一次。前端通过 core/request.js 解包 data，失败时显示 message。

```json
{"success":true,"ok":true,"code":200,"message":"成功","data":{}}
```

```json
{"success":false,"ok":false,"code":40001,"message":"page 必须是最多 10 位的正整数","error":"page 必须是最多 10 位的正整数","data":null}
```

保留原有 ok、error 与 data。错误码为 HTTP 状态乘 100 再加 1。400 表示参数或业务校验失败，403 表示资源路径越界，404 表示接口或查询对象不存在，500 表示服务内部异常。旧版会忽略部分无效值，当前版本对非法分页、排序、数值和 JSON 明确返回 400。

| 方法与路径 | 参数 | data |
| --- | --- | --- |
| GET /health | 无 | 版本、状态及集合计数 |
| GET /meta | 无 | 楼盘、枚举、规则、默认分页 |
| GET /intentions | 无 | 共享访客的意向房源，按登记时间倒序 |
| PUT /intentions/{uid} | 空对象，仅限在售 | unit_id 和首次登记时间 intent_at，单位为 Unix 秒 |
| DELETE /intentions/{uid} | 允许撤销已下架的意向 | unit_id 和归零的 intent_at |
| GET /notifications | 无 | 近七天到访及未来预约的当前状态，另含待确认及已确认、距到访大于 0 且不超过 30 分钟的提醒。仅含 key、location、visit_time、status、created、reminder |
| GET /overview | 无 | 楼盘、房源与分布统计 |
| GET /projects | 无 | 楼盘列表 |
| GET /projects/{id} | 楼盘 ID | 楼盘详情 |
| GET /buildings | 可选 project_id | 楼栋列表 |
| GET /buildings/{id}/grid | 楼栋 ID | building、floors、stats |
| GET /layouts | 可选 project_id | 含评分的户型列表 |
| GET /layouts/rank | top 默认 10，algorithm 默认 quick | 排行数组 |
| GET /layouts/{id} | 户型 ID | 户型详情 |
| GET /layouts/{id}/evaluate | 户型 ID | 六维报告与户型 |
| POST /layouts/compare | layout_ids 为 1–4 个字符串，可选 weights 数值映射 | layouts、reports、report_text 等，单项用于调权评估 |
| GET /units | 见下文 | items、total、pages、page、page_size、排序信息 |
| GET /units/{id} | 房源 ID | unit、layout、project、building、report |
| GET /units/{id}/evaluate | 房源 ID | 含房源数据的评估报告 |
| POST /advisor/recommend | profile 对象，可选 top_n 默认 6 | recommendations、advice、total_candidates 等 |
| GET /favorites | 固定 guest | 收藏详情列表 |
| POST /favorites | unit_id | favorite_id、duplicated |
| DELETE /favorites/{id} | 房源 ID | ok |
| GET /appointments | 可选 status、visit_date、name | 预约列表，按创建时间倒序；visit_date 为 YYYY-MM-DD，name 去除首尾空白后子串匹配 |
| POST /appointments | unit_id、visitor_name、phone、visit_time，可选 remark，均为字符串 | appointment；校验房源在售、合法未来时间与重复预约 |
| PUT /appointments/{id} | 预约 ID 和 status | 更新后的 appointment；仅允许合法状态迁移 |
| DELETE /appointments/{id} | 预约 ID | ok |
| GET /admin/dashboard | 无 | 概览、近期预约、趋势 |
| POST /admin/seed | 空对象，覆盖全部演示数据 | 初始化计数 |

## 房源与推荐

- `distinct_layout` 默认为 0。传 1 时先筛选、排序，再按 layout_id 取第一套并统计 matching_units，最后分页。total 表示符合条件的户型数。
- 列表、房源详情、单套评估与推荐采用房源自身的 orientation。户型评估和户型对比采用户型默认朝向。rooms 中 access 为相邻房间的数组下标，-1 表示入户，-2 表示未配置。facades 按图纸的上、右、下、左用 N、E、S、W 记录开窗侧。
- 示例 `GET /api/units?project_id=P001&page=2&page_size=7&sort_by=price&order=asc`。page 和 page_size 均为最多十位的正整数，默认 1、12。超出末页返回空 items。支持 project_id、building_id、layout_id、status、orientation、bedrooms 和 keyword。
- price_min、price_max 使用万元，area_min、area_max 使用平方米。下限不能大于上限。sort_by 允许 score、price、unit_price、area、floor、bedrooms、efficiency，order 允许 asc 或 desc，默认 score 降序。algorithm 允许 quick、heap、merge、bubble、insertion、tim。
- profile 可包含 family、budget_min、budget_max、prefer_orientation、floor_pref、min_bedrooms 和 weights。预算使用万元，房间数为非负整数。维度标识从 /meta 的 rules 获取。
- 预约 visit_time 使用 YYYY-MM-DD HH:mm，phone 为 11 位数字字符串。提交时校验：房源存在且状态为「在售」；姓名与手机号必填；看房时间格式合法且晚于服务器当前时间；同一手机号、同一房源、同一看房时间已有未取消的预约时拒绝重复提交（返回 400 与可读原因，不新增记录）。
- 预约状态迁移规则：待确认 → 已确认 / 已取消；已确认 → 已完成 / 已取消；已完成与已取消不可再变更。非法迁移返回 400，原记录与通知保持不变。状态名称使用 /meta 中的 appointment_statuses。
- GET /appointments 的 visit_date 仅接受 YYYY-MM-DD（非法格式或不存在的日期返回 400），按看房日期匹配；name 去除首尾空白后与看房人姓名做子串匹配；两者均可与 status 组合，空结果返回 200 与空数组。

## 评估权重与归一化约定（POST /api/layouts/compare）

- `weights` 为可选对象，键必须属于 6 个合法评估维度：`daylight`（采光条件）、`ventilation`（通风效果）、`circulation`（空间动线）、`efficiency`（面积得房率）、`functionality`（功能完备度）、`orientation`（朝向优劣）。
- **默认行为**：未传 `weights`、传 `null` 或传空对象 `{}` 时，采用默认权重（`0.24 / 0.20 / 0.16 / 0.16 / 0.14 / 0.10`）。
- **缺失维度补齐规则**：仅传入部分维度时，未传入的维度按默认权重补齐，再对全部 6 个维度按比例归一化。
- **归一化精度**：有效权重归一化后各维度保留 6 位小数，总和误差小于 `0.00001`；报告中每个维度的 `weighted = round(score * weight, 2)`，总分 `total = round(sum(weighted), 1)`，可逐维复算。
- **非法值反馈（均返回 HTTP 400）**：
  - `weights` 不是 JSON 对象；
  - 包含未知维度键（提示具体未知键名）；
  - 任一维度值为非有限数字、布尔值或负数（提示具体维度）；
  - 传入的维度权重全部为 `0`（提示“权重不能全为 0，至少需有一个维度大于 0”）。
