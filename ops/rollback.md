# 回滚到指定 commit（TP-43）

目标：应用代码回到已知 SHA，**不删除事件**。投影可重建（TP-37 bootstrap）。

## 步骤

1. 确认当前备份已完成且 `SHA256SUMS` 校验通过。
2. `sudo systemctl stop ailos-api`
3. `sudo git -C /opt/ailos fetch --tags`
4. `sudo git -C /opt/ailos checkout <commit>`
5. 如该 commit 变更了 Python 依赖：在 `/opt/ailos` 重装 `packages/domain` 与 `apps/api`（不另引未批准依赖）。
6. 如该 commit 变更了 Web：`VITE_API_BASE=https://YOUR_DOMAIN npm run build -w ailos-web`
7. `sudo systemctl start ailos-api`
8. `ops/healthcheck.sh`
9. 跑 TP-41 smoke：Goal → Next Action 作答 → committed Evidence。

## 禁止

- `DELETE FROM learning_event`
- `TRUNCATE learning_event`
- `DROP TABLE learning_event`
- 对非 `ailos_test_*` 库做测试用 DROP/TRUNCATE（TP-39）
- 把密钥写进 git 或前端

`learning_event` 在 schema 上是追加日志，UPDATE/DELETE 触发器会拒绝。回滚只换代码，不改历史事件。
