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
| Internet | 公开题库与教育资源 | 补覆盖 | `[P1 构建最小版]` |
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
2. Internet 采集管线最小版：手工粘贴 URL/文本 + 可选少量公开页抓取。  
3. AI 生成：现有 Examiner 提案流。

高考科目内容包、全自动站点爬虫矩阵：`[仅架构占位]`。

---

## 4. 工程自律（家庭自用，非领域禁令）

本系统个人家庭自用，允许采集互联网**公开**题目，仅本地存储、不对外分发。

自律（工程，不是「禁止采集」领域规则）：

- 遵守目标站点 robots.txt 与公开 ToS 中的自动化条款。
- 限制访问频率，失败退避，禁止压垮站点。
- 保留来源 URL 与采集时间，便于日后删除。
- 不把采集库再发布到公网。

---

## 5. 与学校 / 错题

Student 层材料同时进入 School.HomeworkItem（若有截止）与 Mistake（若失败）。  
Official 层提供 exam_weight 与 L1/L2 权威。

---

## 6. 测试

- 未过 Review 的 Item 不能被 Item Selector 选中。
- 重复指纹不得产生两条 published。
- 无 L2 标签不得 published（L4 可在 P1 暂缺但必须 `incomplete_tag`）。
