# 参与开发

从[分工表](docs/team-division.md)选取一项任务，确认前置任务已合入上游 main。下例以组员 A 的 #2 为例。

```bash
git fetch origin
git switch -c fix/appointment-preselect origin/main
python -m unittest discover -s tests -v
git status --short
git add frontend/js/pages/appointments.js
git commit -m "fix: 等待房源列表加载后预选目标房源"
git push -u origin fix/appointment-preselect
```

以上假设 origin 指向上游且有写权限。若使用个人 Fork，请从上游 main 建分支，将最后一步的目标改为个人 Fork 对应的远端。本次重构目录中 origin 指向上游，fork 指向个人仓库。按实际改动逐项暂存代码和测试，排除 backend/data、output 和本机配置。

向 jiejjjjj/haofang-selection-system 的 main 发起 PR。正文填写 `Closes #2`，附上复现步骤、修改前后的结果、测试命令和未覆盖情形。请求另一位同学 Review，处理意见后继续推送到同一分支。提交人负责复测，组长核对接口与验收标准后决定合并。
