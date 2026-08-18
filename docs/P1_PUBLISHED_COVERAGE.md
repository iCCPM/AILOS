# P1 关键链 published 覆盖矩阵（TP-42）

权威范围 **K** = `packages/domain/src/ailos_domain/content/alg_chain_draft_bank.py` 的 `L4_TO_L2`（33 个 L4：ALG-RAT / EXP / MUL / FAC / EQ1 / FRAC）。ALG-QUAD 既有草案库不扩进本包。

## 发布入口（必须显式）

```bash
python -m ailos_domain.content.publish_p1_pack
```

该命令一次性走现行九步流水线 + TP-21 QA 门（`run_to_publish`），打印覆盖矩阵与 Item Selector 抽样报告。

**禁止**在 API `lifespan` / `bootstrap` / `ContentEngine` 构造时自动发布。`draft` / `ingested` / `rejected` 永不可被 ItemSelector 选中。

## 门槛（不放松 QA）

K 中每个 L4：≥6 道 published 客观题 + ≥2 个解答骨架；必须有 L4、Bloom `competency`、唯一题干指纹。客观答案来自草案确定性校验，不经 LLM 改写。

现场矩阵以 CLI 输出为准；回归见 `packages/domain/tests/test_tp42_published_pack.py`。
