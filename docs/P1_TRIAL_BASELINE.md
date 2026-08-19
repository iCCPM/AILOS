# P1 试用候选 commit 与测试基线

**权威：** 本文。INDEX / TRACEABILITY 只指向此处，不重复定义哈希。  
**阶段：** TP-40 口径已锁定；**f0cdc887（TP-43）暂停发布**（owner 2026-08-19）；发布候选以 `git log -1 --grep=^TP-45:` 为准，待 owner 复验后才可部署。

---

## 1. 已知冲突的唯一口径（TP-40）

| 冲突 | 裁决 | 权威 |
|---|---|---|
| 学科启用 | 只看 `student_profile.enabled_subjects` / `target_exam`；启用是产品配置，不是领域禁令 | Amendment 002 A1 |
| Next Action 优先级 | 考试→作业→Forgetting/红缓冲→Drum→链 | SCHOOL_CONTEXT §3 |
| 采集门槛 | 无 robots.txt / 站点 ToS 前置门槛；仅 `crawl_policy` 节流 | Amendment 003 |
| PaddleOCR | P1 本机可 `AILOS_OCR=paddle`（owner 实证）；CI 强制 Stub；S2-7 = 运行时回归套件 | 本文 + TASK_PACKAGES S2-7 |

不修改冻结内核语义（事件、状态机、BKT/FSRS、QA 门、错题再评）。

---

## 2. 试用候选 commit

| 标记 | SHA | 说明 |
|---|---|---|
| TP-39 完成 | `b698a5b` | PG 测试防毁库守卫；后续 PG 测试只许临时库 `ailos_test_*` |
| PaddleOCR 本机实证 | `eb93a39` | owner 真机 OCR 环境打通；**不是** S2-7 |
| TP-40 施工前 HEAD | `451a878` | 使用说明入口与设置题库浏览 |
| TP-40 完成 | 本仓库 `TP-40: P1 SSOT 与试用基线收口` | SHA 以 `git log -1 --grep=^TP-40:` 为准 |
| TP-41 完成 | 本仓库 `TP-41: 单学生真实证据垂直闭环` | SHA 以 `git log -1 --grep=^TP-41:` 为准 |
| TP-42 完成 | 本仓库 `TP-42: P1 关键链最小 published 内容包` | SHA 以 `git log -1 --grep=^TP-42:` 为准 |
| TP-43 完成（暂停发布） | `f0cdc887` | 本地 ops/备份恢复交付；**暂停 VPS 发布** |
| TP-44 完成 | 本仓库 `TP-44: 修复 P1 发布候选真实性与恢复门禁` | SHA 以 `git log -1 --grep=^TP-44:` 为准 |
| 发布候选 | 本仓库 `TP-45: 收口 P1 学生配置与发布候选` | SHA 以 `git log -1 --grep=^TP-45:` 为准；无 VPS/DNS/TLS 权限前不部署 |

---

## 3. 测试基线（与 CI 对齐）

PG 测试必须带开发库 DSN 时仍由 TP-39 守卫重定向到 `ailos_test_*`，禁止对 `/ailos` 开发库 DROP/TRUNCATE。

```bash
python -m pip install -e "./packages/domain[dev]"
python -m pip install -e "./apps/api[dev]"
ruff check packages/domain apps/api
pytest packages/domain
pytest apps/api

npm ci
npm run lint
npm test
```

CI 工作流：`.github/workflows/ci.yml`（domain + api + contracts/web）。

---

## 4. 文档链接检查

`packages/domain/tests/test_tp40_ssot.py` 扫描现行文档相对链接与 TP-40 口径残留。SUPERSEDED 文件只读不改。
