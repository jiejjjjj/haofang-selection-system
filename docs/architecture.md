# 系统架构

以一次房源列表查询为例，页面收集筛选项，调用独立客户端。路由验证参数后交给房源服务，服务通过楼盘目录取得关联数据，计算评分、排序并分页。HTTP 层只负责编码响应。

```mermaid
flowchart TD
  Page[pages/units.js] --> Client[api/units.js]
  Client --> Request[core/request.js]
  Request --> Server[api/server.py]
  Server --> Router[core/router.py]
  Router --> Route[api/routes/units.py]
  Route --> Unit[UnitService]
  Unit --> Catalog[CatalogService]
  Unit --> Algorithms[评分与排序]
  Unit --> Repo[Repository]
  Catalog --> Repo
  Repo --> Files[六个 JSON 集合]
```

## 后端边界

- main.py 创建 HaoFangService 并传给 serve。每台服务持有自己的路由和锁。测试通过 Repository.at 指定数据目录，可单独传入前端目录。
- catalog 处理楼盘、楼栋、户型与排行。unit 负责筛选、详情、楼层网格。evaluation 调用算法处理评估、对比与推荐。favorite 通过 unit 补全房源详情。appointment 管理预约。statistics 依赖 catalog 和 appointment 汇总报表。
- 新路由放在 backend/api/routes 下，按顺序声明 ROUTES，固定路径应先于同形参数路径。新增路由组时在 MODULES 注册。业务层不导入 HTTP 处理器。旧服务方法通过门面保留，算法导入路径已迁移至 backend.algorithms。
- JSON 单文件使用同目录临时文件替换。锁覆盖单台服务器的 API 调用，跨进程和多文件写入不具备事务保证。演示环境使用固定 guest，无账号隔离或后台鉴权，请限本机演示使用。

## 前端边界

app.js 装配九个视图和事件。页面通过 core/router.js 切换，core/store.js 管理共享状态。请求集中走 core/request.js，页面通过 api 目录的客户端取数。页面自己的表单事件随页面模块维护。详情、选择器、分页和权重控件由 components 复用。

浏览器直接加载 ES 模块，无打包步骤。css/style.css 依次导入基础样式、布局、组件、页面、弹层和响应式规则。修改时避免改变选择器优先级和导入次序。
