# 7 天试用验收表（TP-43）

对象：1 名学生（中考方向）+ 已启用学科配置。禁止积分/徽章/签到。

| 日 | 检查项 | 期望 | 记录（日期/结果） |
|---|---|---|---|
| D0 | HTTPS 打开 Web，非公网裸奔 `:8000` | 证书有效；API 仅 127.0.0.1 | |
| D0 | `/health` | `status=ok` 且 `postgres=ok` | |
| D0 | TP-41 smoke：设目标→作答→Evidence | 事件链真实，无 golden/fixture | |
| D0 | 错题未再评 | Mistake 非 Resolved | |
| D1 | `systemctl restart ailos-api nginx postgresql` | 自动起来；Query 与重启前一致 | |
| D1 | 每日备份 cron | 新时间戳目录 + SHA256SUMS | |
| D2 | 备份恢复到 `ailos_test_*` | event/evidence/mistake/uploads 对账一致 | |
| D3 | 回滚演练到上一发布 commit | 事件仍在；健康检查通过 | |
| D4–D6 | 学校优先：考试/作业 vs 系统 New | 到期作业压制 New | |
| D7 | 内容仍走 QA 门；无自动发布草案 | published 仅经 CLI/评审 | |

阶段二未立项、本表不覆盖：多账号、RLS、小升初/高考图谱、S2-5 运维制度化。
