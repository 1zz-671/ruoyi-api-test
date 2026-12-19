# JMeter 压测说明

## 被测接口
`GET /system/user/list?pageNum=1&pageSize=10`（用户列表查询，最典型的读接口）

## 压测模型
梯度并发：5 → 20 → 50 并发，每档持续 30s，观察响应时间 / 吞吐 / 错误率变化拐点。

## 使用步骤
1. 打开 JMeter → 加载 `user_list_load.jmx`
2. 修改「HTTP 默认值」里的服务器地址为你的被测系统（默认 localhost:8080）
3. 先在「HTTP 信息头管理器」里补一个 `Authorization: Bearer <token>`（先用接口自动化或手工登录拿 token）
4. 运行，用「聚合报告」查看：
   - Average（平均响应时间）
   - 90% Line（90 分位）
   - Error%（错误率）
   - Throughput（吞吐量 req/s）

## 性能小结模板（面试可直接用）
- 5 并发：平均响应 xx ms，错误率 0%，系统表现稳定
- 20 并发：响应上升至 xx ms，出现 xx ms 抖动，错误率仍为 0
- 50 并发：响应突破 xx ms，错误率上升至 x%，达到系统瓶颈
- 结论：当前环境下该接口在 20 并发内可平稳承载，瓶颈点约在 30~40 并发
