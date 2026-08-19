# AILOS P1 手工试用部署（TP-43 / TP-45）

权威：本文 + `docs/AILOS_TASK_PACKAGES.md` TP-43 / TP-45。  
**不是 S2-5**：此处只覆盖单学生 VPS 手工试用，不建多账号、RLS、监控平台或自动弹性。

标准外部前置仅 **systemd / nginx / PostgreSQL client**。应用运行时依赖不新增（仍为现有 Python/Node 包）。

密钥、证书、`.env` **不得**进入仓库或前端包。备份清单只记库名与 git SHA，不记 DSN。

## 1. 发布 commit

干净发布候选以 `docs/P1_TRIAL_BASELINE.md` 为准（`git log -1 --grep=^TP-45:`）。

## 2. 环境变量

复制 [`env.example`](./env.example) 到 **仓库外** `/etc/ailos/ailos.env`（权限 `0600`，属主 `ailos`）。  
systemd `EnvironmentFile=` 读取该文件。前端构建时设置 `VITE_API_BASE=https://YOUR_DOMAIN`，使浏览器走同域 nginx 反代，而不是公网 `:8000`。

## 3. 本机 / VPS 安装步骤

```bash
# 系统包：python3.11+, nginx, postgresql-client, node 22
sudo useradd --system --home /opt/ailos --shell /usr/sbin/nologin ailos
sudo git clone <repo> /opt/ailos
sudo git -C /opt/ailos checkout <TP-45-commit>
cd /opt/ailos
python3 -m venv /opt/ailos/.venv
/opt/ailos/.venv/bin/pip install -e "./packages/domain[dev]" -e "./apps/api[dev]"
cd /opt/ailos && npm ci && VITE_API_BASE=https://YOUR_DOMAIN npm run build -w ailos-web
sudo mkdir -p /var/lib/ailos/uploads /var/backups/ailos /etc/ailos/tls
sudo cp ops/systemd/ailos-api.service /etc/systemd/system/
sudo cp ops/nginx/ailos.conf /etc/nginx/sites-available/ailos
# 填证书路径与 YOUR_DOMAIN 后：
sudo ln -s /etc/nginx/sites-available/ailos /etc/nginx/sites-enabled/ailos
sudo systemctl daemon-reload

# 显式初始化 P1 Student A（禁止 API 启动自动写入 student_profile）
sudo -u ailos bash -c 'set -a; source /etc/ailos/ailos.env; set +a; /opt/ailos/.venv/bin/python -m ailos_api.init_p1_student'
sudo systemctl enable --now ailos-api nginx
```

API **只监听** `127.0.0.1:8000`。公网只开放 443（及 80→443）。不要把 uvicorn 绑到 `0.0.0.0`。

无 `student_profile` 时 API 启动 fail-closed。第二次执行初始化 CLI 为幂等（`written=0`，`skipped_existing=1`），且不覆盖已有档案。

## 4. 健康检查

```bash
ops/healthcheck.sh          # 本机 127.0.0.1
# 外部：curl -fsS https://YOUR_DOMAIN/health
```

期望 JSON：`status=ok` 且 `postgres=ok`。Web 静态由 nginx 提供；`/commands` `/queries` `/uploads` `/health` 反代到 API。

重启自动恢复：`Restart=always`。进程起来后 TP-37 bootstrap 从 `learning_event` 重放投影，事件不丢。

## 5. 每日备份

```bash
# crontab -u ailos
15 3 * * * /opt/ailos/ops/backup.sh
```

产物：`/var/backups/ailos/ailos-YYYYMMDDTHHMMSSZ/`（表 COPY + uploads + `MANIFEST.json` + `SHA256SUMS`）。

## 6. 恢复（先独立临时库）

```bash
# 必须恢复到 ailos_test_* ；对账后再考虑生产切换
createdb ailos_test_restore_manual
AILOS_DATABASE_URL=postgresql://ailos:CHANGE_ME@127.0.0.1:5432/ailos_test_restore_manual \
  /opt/ailos/.venv/bin/python -m ailos_api.backup_restore restore \
  --archive /var/backups/ailos/ailos-<stamp> \
  --upload-dir /tmp/ailos-restore-uploads
```

对账：`learning_event` / `evidence` / `mistake` 主键集合 + 上传文件 SHA256 与备份源一致。然后重启 API，跑 TP-41 smoke（Goal→作答→Evidence）。

生产库恢复需同时给出：

```bash
AILOS_DATABASE_URL=postgresql://ailos:CHANGE_ME@127.0.0.1:5432/ailos \
  /opt/ailos/.venv/bin/python -m ailos_api.backup_restore restore \
  --archive /var/backups/ailos/ailos-<stamp> \
  --upload-dir /var/lib/ailos/uploads \
  --i-understand-production \
  --expected-database ailos
```

缺 `--expected-database`、库名与 `current_database()` 不一致、或目标为默认 `postgres` 库时 fail-closed，且不得调用迁移。默认拒绝非 `ailos_test_*` 目标，避免误伤开发库（TP-39）。本文不执行真实生产恢复。

## 7. 回滚

见 [`rollback.md`](./rollback.md)。回滚代码 **禁止** `DELETE`/`TRUNCATE` `learning_event`。

## 8. 7 天试用验收

见 [`trial_acceptance.md`](./trial_acceptance.md)。

## 9. 缺 VPS / DNS / 证书时

先完成本仓库全部本地交付物与 `ailos_test_*` 恢复对账测试；再按 `AGENTS.md` §6 上报外部卡点。不得伪造已上线截图。
