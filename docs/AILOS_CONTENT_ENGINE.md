# Content Engine

**Status:** Phase 0.6 Canonical  
**取代：** [SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md](./SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md)（SUPERSEDED，保留来源对照）  
**关闭延续：** 内容从哪来 — 四层来源 + 统一流水线。

---

## 1. 四层来源

| 层 | 内容 | 价值 | Phase |
|---|---|---|---|
| Official | 课标、考试说明、教材结构（bnup_ref）、公开真题 | 结构与权重权威 | `[P1 构建]` 先行 |
| Student | 校内作业、试卷、错题、拍照 | **最高价值**（真实被考分布） | `[P1 构建]` 先行 |
| Internet | 公开题库与教育资源 | 补覆盖 | `[P1 构建]` 空闲时段自动采集 |
| AI-generated | Examiner/Generating 草案 | 补缺与变式 | 沿用提案→校验→入库 |

任何来源的题目 **必须走完流水线** 才进入可选题库（`Item.status=published`）。

---

## 2. 统一流水线

```text
Ingestion
  → OCR（图/PDF；纯文本跳过）
  → Parsing（题干/选项/答案/解析分离）
  → Normalization（LaTeX、单位、题型 schema）
  → Knowledge Tagging（Subject + L2/L4 + Skill/Bloom）
  → Deduplication（指纹：题干规范化哈希 + 图感知）
  → Difficulty Estimation（规则初值 + 事后 IRT [仅架构占位]）
  → Quality Review（QA 门，见 Quality Engine）
  → Variant Generation（可选，Mistake/Examiner）
  → Item Selection（供 Assessment / 关键链）
```

缺 Tagging 或 Review 失败 → 不得 Selection。

---

## 3. Phase 1 启用顺序

1. Student 层拍照 + Official 真题/课标映射。  
2. Internet 自动采集：站点源注册表 + 空闲时段调度爬取（增量、指纹去重、全量走统一流水线解析入库）；手工粘贴 URL/文本保留为单条兜底入口。  
3. AI 生成：现有 Examiner 提案流。

高考科目内容包：`[仅架构占位]`。

---

## 4. 使用边界与工程自我保护（家庭自用）

本系统个人家庭自用，采集互联网**公开**题目，仅本地存储、不对外分发、不作商业用途、不把采集库再发布到公网。

采集策略（所有者决策，2026-08-16 起生效）：

- **不设 robots.txt / 站点 ToS 前置门槛**；采集范围不做白名单限制，站点源注册表可自由扩展，最大范围采集公开试题。
- 保留来源 URL 与采集时间，便于日后删除。
- 仅保留一项工程自我保护：可配置的并发/间隔参数（`crawl_policy`）。其目的不是合规限制，而是降低目标站点封禁 IP 的风险、保障长期可持续采集；默认保守，所有者可自由调高或关闭。

---

## 5. 与学校 / 错题

Student 层材料同时进入 School.HomeworkItem（若有截止）与 Mistake（若失败）。  
Official 层提供 exam_weight 与 L1/L2 权威。

---

## 6. 测试

- 未过 Review 的 Item 不能被 Item Selector 选中。
- 重复指纹不得产生两条 published。
- 无 L2 标签不得 published。**收紧（2026-08-17 owner 批准）：** L2 已有已发布 L4 时必须挂 L4；`incomplete_tag` 仅对无 L4 后代的 L2（如 ZKS 引用型专题）合法，禁止静默缺省。
