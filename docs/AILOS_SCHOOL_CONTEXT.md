# School Context

**Status:** Phase 0.6 Canonical  
**标签：** 学校模型最小版 `[P1 构建]`；排课同步/多班级 `[仅架构占位]`

**原则：学校是主系统，AILOS 是辅助系统。**

---

## 1. 为什么存在

学生的真实时间与高价值内容首先来自学校：上课、作业、测验、期中期末、中考模拟。  
AILOS 不得用系统任务覆盖校内义务。课表与进度**不是掌握来源**（掌握仍只来自 Evidence）。

---

## 2. 实体

| 实体 | 职责 | 核心字段 | Owner |
|---|---|---|---|
| SchoolCalendar | 学年校历（假日、考试周） | year, region, days[] | School |
| Semester | 学期窗 | start, end, name | School |
| ClassSchedule | 一周课表（约束，非掌握） | weekday, period, subject, duration | School |
| TeachingProgress | 学校当前讲到哪（L2/L3 锚点） | subject, l2_id?, l3_id?, as_of | School |
| HomeworkQueue | 学校作业队列 | due_at, subject, source_ref, status | School |
| ExamSchedule | 校内/中考日程 | exam_type, at, subjects[], weight | School |
| HomeworkItem | 一份作业或试卷实例 | content_item_id?, photo_refs[], parsed | School |

TeachingProgress 只影响「学校约束」与内容对齐，**不写 Mastery**。

---

## 3. 优先级（Planning 强制）

```text
1. 校内考试（ExamSchedule，48h 内）
2. 到期/将到期学校作业（HomeworkQueue）
3. Forgetting / Buffer 红（保住已会，避免考场回退）
4. Drum 上的系统学习任务
5. 关键链其他节点
```

冲突时：系统 New 任务让路；写入 `SchoolConstraint`（Time / Exam 类约束的来源=`school`）。

实现接通：`packages/domain/.../planning/school_priority.py` 单内核（TP-13 考试 48h + **TP-29 作业到期/将到期**）；数据源为 TP-23 `exam_schedule` / `homework_item` → `DeclaredSchoolOccupancy`。

OR-Tools 输入必须包含：课表占用槽、作业截止、考试日前 Exam Buffer。

---

## 4. 与 Content / Mistake 打通

```text
校内试卷 / 作业拍照
  → Content Engine Ingestion（source=student_school）
  → OCR → Parsing → Tagging
  → 错题进入 Mistake Engine
  → 作业条目进入 HomeworkQueue（完成态与学校截止分离）
```

校内材料是 **最高价值内容源**（学生真实被考的分布）。  
`[P1 构建]`：拍照入口 + 手工确认截止日。  
课表 API / 学校官方同步：`[仅架构占位]`。

---

## 5. 配置与范围

Phase 1：一名学生；日历手录考试日 + 作业拍照；课表可先用「工作日晚间可用窗」近似，完整 ClassSchedule UI `[仅架构占位]`。

---

## 6. 测试

- 考试日前 48h，Next Action 不得优先无关系统新课。（已接通：TP-13 内核 + TP-23 真实考试日程接线）
- 作业到期与系统任务冲突 → 作业胜。（**已接通：TP-29** — `school_priority` 单内核消费 `HomeworkItem`→`HOMEWORK` occupancy；到期/24h 内将到期压制 ChainLearn，Next Action 优先校内作业）
- TeachingProgress 变化不产生 MasteryUpdated。
