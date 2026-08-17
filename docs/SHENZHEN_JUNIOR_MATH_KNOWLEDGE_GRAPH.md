# 深圳初中数学知识图谱

**Status:** Phase 0.5 Canonical + Phase 0.6 粒度补丁  
**内容包 ID：** `sz_junior_math`  
**Phase 1：** 仅**启用**本包（领域仍支持其他 Subject / 学段，见 Amendment 002）  
**教材锚点：** 北师大版（2024 课标修订，深圳在用）  
**课标锚点：** 《义务教育数学课程标准（2022 年版）》7–9 年级  
**考试锚点：** 深圳市初中学业水平考试·数学（闭卷，90 分钟，100 分）

本文件是 **L1/L2 权威清单** + L3/L4 **命名规范** + ALG-QUAD **范例展开** + §4b **全量 L3/L4 展开**。  
其他学科 L1–L4：`[仅架构占位]`。边的权威在依赖图。

节点仍是图，不是教材目录树。教材章节只做 `source_ref`，不作父子唯一结构。

---

## 1. 一级知识域

| ID | 名称 | 课标对应 | 中考功能 |
|---|---|---|---|
| ALG | 数与代数 | 数与式、方程与不等式 | 计算、化简、方程不等式 |
| FUN | 函数 | 数与代数·函数（本图谱单列，便于关键链） | 一次/反比/二次，压轴高频 |
| GEO | 图形与几何 | 图形的性质/变化/坐标 | 证明、圆、三角、变换 |
| STP | 统计与概率 | 抽样与数据分析、随机事件概率 | 中档解答题稳定考点 |
| MOD | 数学建模 | 综合与实践 | 情境题、综合实践 |
| ZKS | 中考专题 | 考试说明题型与综合 | 组卷与考前缓冲，不是独立新知识 |

---

## 2. 二级知识点（L2）

每个 L2 在实现时可再拆 L3（课时级）。Phase 1 规划与约束至少打到 L2。

### 2.1 数与代数（ALG）

| ID | 名称 | 年级带 | 北师大版锚点（约） |
|---|---|---|---|
| ALG-RAT | 有理数及其运算 | 7 | 七上·有理数 |
| ALG-EXP | 整式（字母表示数、加减） | 7 | 七上·整式及其加减 |
| ALG-MUL | 整式的乘除与乘法公式 | 7 | 七下·整式的乘除 |
| ALG-FAC | 因式分解 | 8 | 八下·分解因式 |
| ALG-FRAC | 分式 | 8 | 八下·分式 |
| ALG-REAL | 实数 | 8 | 八上·实数 |
| ALG-RAD | 二次根式 | 8–9 | 随实数/方程 |
| ALG-EQ1 | 一元一次方程 | 7 | 七上·一元一次方程 |
| ALG-EQ2 | 二元一次方程组 | 8 | 八上·二元一次方程组 |
| ALG-INEQ | 一元一次不等式（组） | 8 | 八下·不等式 |
| ALG-QUAD | 一元二次方程 | 9 | 九上·一元二次方程 |
| ALG-REASON | 代数推理与恒等变形 | 7–9 | 课标新增强调 |

### 2.2 函数（FUN）

| ID | 名称 | 年级带 | 锚点 |
|---|---|---|---|
| FUN-VAR | 变量之间的关系 | 7 | 七下·变量之间的关系 |
| FUN-CON | 函数概念与表示 | 8 | 一次函数前 |
| FUN-LIN | 一次函数 | 8 | 八上·一次函数 |
| FUN-INV | 反比例函数 | 9 | 九上·反比例函数 |
| FUN-QUAD | 二次函数 | 9 | 九下·二次函数 |
| FUN-REL | 函数与方程/不等式的关系 | 9 | 二次函数与方程 |
| FUN-APP | 函数应用 | 8–9 | 情境与最值 |

### 2.3 图形与几何（GEO）

| ID | 名称 | 年级带 | 锚点 |
|---|---|---|---|
| GEO-3D | 立体图形与展开/三视图入门 | 7 | 七上·丰富的图形世界 |
| GEO-BASIC | 基本平面图形（线、角、多边形初识） | 7 | 七上·基本平面图形 |
| GEO-PAR | 相交线与平行线 | 7 | 七下·相交线与平行线 |
| GEO-TRI | 三角形与全等 | 7 | 七下·三角形 |
| GEO-AX | 轴对称 | 7 | 七下·轴对称 |
| GEO-PYTH | 勾股定理 | 8 | 八上·勾股定理 |
| GEO-COORD | 平面直角坐标系与位置 | 8 | 八上·位置与坐标 |
| GEO-TRANS | 平移与旋转 | 8 | 八下·平移与旋转 |
| GEO-QUAD | 平行四边形 | 8 | 八下·平行四边形 |
| GEO-SQ | 特殊平行四边形 | 9 | 九上·特殊平行四边形 |
| GEO-SIM | 图形的相似 | 9 | 九上·相似/证明 |
| GEO-PROOF | 几何证明（推理格式） | 8–9 | 八上证明起 |
| GEO-TRIG | 锐角三角函数 | 9 | 九下·直角三角形边角关系 |
| GEO-CIRC | 圆 | 9 | 九下·圆 |
| GEO-PROJ | 投影与视图 | 9 | 九上·视图与投影 |

### 2.4 统计与概率（STP）

| ID | 名称 | 年级带 | 锚点 |
|---|---|---|---|
| STP-COL | 数据的收集与表示 | 7 | 七上·数据的收集与整理 |
| STP-ANA | 数据的分析（集中/离散） | 8 | 八上·数据的分析 |
| STP-PR1 | 频率与概率初步 | 7 | 七下·频率与概率 |
| STP-PR2 | 概率的进一步认识 | 9 | 九上·概率 |
| STP-APP | 统计决策与图表综合 | 8–9 | 中考统计解答题 |

### 2.5 数学建模（MOD）

| ID | 名称 | 说明 |
|---|---|---|
| MOD-EQ | 方程/不等式建模 | 折扣、行程、工程等 |
| MOD-FUN | 函数建模 | 最值、变化率直觉 |
| MOD-GEO | 几何度量建模 | 测高、路径 |
| MOD-STA | 统计建模 | 用样本推断与比较 |
| MOD-PRJ | 综合与实践课题 | 课标课题，服务素养不单考记忆 |

### 2.6 中考专题（ZKS）

专题**引用**上述节点，不发明新数学对象。

| ID | 名称 |
|---|---|
| ZKS-CALC | 计算与化简专练 |
| ZKS-EQ | 方程与不等式综合 |
| ZKS-FUN | 函数图象与性质综合 |
| ZKS-PRF | 几何证明专题 |
| ZKS-CIRC | 圆与三角综合 |
| ZKS-STP | 统计概率应用 |
| ZKS-DYN | 动态几何 / 存在性 |
| ZKS-NEW | 新定义 / 阅读理解 |
| ZKS-CAP | 压轴综合 |

---

## 3. 粒度：L1–L4

| 层 | 名称 | ID 规范 | 职责 | Mastery |
|---|---|---|---|---|
| L1 | KnowledgeDomain | `ALG` `FUN` … | 领域导航 | 不上卷为真相 |
| L2 | Topic | `ALG-QUAD` | 规划链、考试权重 | **读模型上卷** |
| L3 | Lesson | `ALG-QUAD-L3-{slug}` | 课时/教材对照 | 不对齐 BKT |
| L4 | Skill unit | `ALG-QUAD-L4-{slug}` | 原子能力 / KC | **BKT + FSRS 挂载** |

论证：BKT 假设一次更新一个知识组件。L2「一元二次方程」混合概念、解法与应用，会把「会套公式、不会列方程」平均成假掌握。L4 分离解法与应用后，Drum 才能落在真正卡住的技能。L3 只对齐学校进度（Contains），避免把课时当掌握。

Contains：`L1-Contains-L2-Contains-L3`；L4 通过 Contains 或 Derived 挂在 L2（可跨 L3）。Prerequisite 主要连 L2（链）与关键 L4（精细 Drum）。

全量 L3/L4 展开：已由 AI 草案经 owner 裁决发布（2026-08-17，见 §4b）——43 个非 ZKS L2 全部展开到 L4，其 mastery 粒度随之升级为 `l4`；ZKS 引用型专题不展开（§2.6），维持显式 `l2_fallback`。

### 3.1 必填字段

Constitution 字段 + `subject`（Mathematics 等）、`stage`、`level`、`content_pack`、`exam_weight`、`bnup_ref[]`、`curriculum_ref`。

---

## 4. 范例：ALG-QUAD 展开到 L4 `[P1 构建]`

### L3（课时，示例）

| ID | 名称 |
|---|---|
| ALG-QUAD-L3-concept | 一元二次方程的意义与一般形式 |
| ALG-QUAD-L3-solve | 解法（配方/公式/因式分解） |
| ALG-QUAD-L3-disc-roots | 判别式与根的情况、根与系数 |
| ALG-QUAD-L3-graph-app | 图象联系与应用题 |

### L4（技能单元）

| ID | 名称 | 典型 Bloom |
|---|---|---|
| ALG-QUAD-L4-concept | 概念与一般形式 | Understand |
| ALG-QUAD-L4-complete-square | 配方法 | Apply |
| ALG-QUAD-L4-formula | 公式法 | Apply |
| ALG-QUAD-L4-factor | 因式分解法 | Apply |
| ALG-QUAD-L4-disc | 判别式 | Analyze |
| ALG-QUAD-L4-vieta | 根与系数关系 | Analyze |
| ALG-QUAD-L4-graph | 与二次函数图象（交点） | Understand/Apply |
| ALG-QUAD-L4-word | 应用题建模 | Apply |
| ALG-QUAD-L4-mixed | 综合题 | Analyze |

同一 L4 可对多个 Skill（Bloom）形成**矩阵**，见 DOMAIN_MODEL。

---

## 4b. 全量 L3/L4 展开（非 ZKS 43 个 L2）

**Status：** 已发布（AI 草案 → owner 裁决发布，2026-08-17，内容治理流程见 DOMAIN_MODEL §2.4「修改：内容治理；AI 仅草案」）。  
**实现：** `packages/domain/src/ailos_domain/knowledge/l34_catalog.py`（ fixtures.py 建图时消费）。  
**ID 规范：** §3，`{L2}-L3-{slug}` / `{L2}-L4-{slug}`；下表只列 slug。  
**范围：** 43 个非 ZKS L2（104 个 L3 课时、181 个 L4 技能单元）；ZKS 专题引用其他节点（§2.6），不展开，mastery 维持 `l2_fallback`。  
**能力矩阵：** 全部 190 个 L4（含 §4 ALG-QUAD）已挂 KP×Skill 矩阵的 recall/understand/apply/analyze 四层 Bloom Skill（2026-08-17 owner 批准；evaluate/create P1 不挂；实现在 `skill_fixtures.py`，权威见 DOMAIN_MODEL §2.4b）。

### ALG 数与代数（ALG-QUAD 见 §4）

#### ALG-RAT 有理数及其运算

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 有理数的概念与数轴 | `concept` 有理数分类与意义；`number-line` 数轴、相反数与绝对值 |
| `ops` 有理数四则运算 | `add-sub` 加减运算与符号法则；`mul-div` 乘除与乘方运算 |
| `mixed` 混合运算与运算律 | `mixed-ops` 有理数混合运算；`law` 运算律简化计算 |

#### ALG-EXP 整式（字母表示数、加减）

| L3 课时 | L4 技能单元 |
|---|---|
| `letters` 字母表示数与代数式 | `expression` 列代数式；`value` 代数式求值 |
| `terms` 整式与同类项 | `concept` 单项式、多项式与次数；`like-terms` 合并同类项 |
| `add-sub` 整式加减与去括号 | `bracket` 去括号与添括号；`add-sub` 整式加减运算 |

#### ALG-MUL 整式的乘除与乘法公式

| L3 课时 | L4 技能单元 |
|---|---|
| `power` 幂的运算 | `power-rules` 同底数幂乘除、幂的乘方、积的乘方 |
| `mul-div` 整式乘除 | `mul` 单项式×多项式、多项式×多项式；`div` 整式除法 |
| `formula` 乘法公式 | `square` 平方差与完全平方公式；`formula-use` 乘法公式化简与求值 |

#### ALG-FAC 因式分解

| L3 课时 | L4 技能单元 |
|---|---|
| `methods` 提公因式与公式法 | `common-factor` 提公因式法；`formula` 公式法（平方差/完全平方） |
| `advanced` 十字相乘与分组分解 | `cross` 十字相乘法；`group` 分组分解法 |
| —（Derived 直挂 L2） | `mixed` 因式分解综合与求值应用 |

#### ALG-FRAC 分式

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 分式的意义与性质 | `concept` 分式有意义条件与基本性质；`simplify` 约分与通分 |
| `ops` 分式运算 | `mul-div` 分式乘除；`add-sub` 分式加减 |
| `equation` 分式方程 | `solve` 解分式方程与验根；`word` 分式方程应用题 |

#### ALG-REAL 实数

| L3 课时 | L4 技能单元 |
|---|---|
| `roots` 平方根与立方根 | `sqrt` 平方根与算术平方根；`cbrt` 立方根 |
| `real` 实数与数轴、估算 | `classify` 无理数识别与实数分类；`estimate` 无理数估算与比较大小；`ops` 实数运算 |

#### ALG-RAD 二次根式

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 二次根式意义与性质 | `concept` 有意义条件与 (√a)²、√(a²)；`simplify` 最简二次根式化简 |
| `ops` 二次根式运算 | `mul-div` 二次根式乘除；`add-sub` 二次根式加减与混合运算 |

#### ALG-EQ1 一元一次方程

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 方程与等式性质 | `concept` 方程、解与等式基本性质 |
| `solve` 解一元一次方程 | `basic` 移项、合并同类项求解；`bracket-frac` 去括号、去分母求解 |
| `word` 列方程解应用题 | `word-quantity` 和差倍分与配套问题；`word-trip` 行程与工程问题 |

#### ALG-EQ2 二元一次方程组

| L3 课时 | L4 技能单元 |
|---|---|
| `solve` 代入与加减消元 | `substitution` 代入消元法；`elimination` 加减消元法 |
| `word` 方程组应用 | `word` 二元应用题（配套、行程、费用） |
| `link` 方程组与一次函数图象 | `graph-link` 方程组的解与两直线交点 |

#### ALG-INEQ 一元一次不等式（组）

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 不等式性质与解集 | `property` 不等式基本性质（含变号）；`number-line` 解集的数轴表示 |
| `solve` 解不等式（组） | `solve` 一元一次不等式求解；`system` 不等式组与整数解 |
| `word` 不等式应用 | `word` 方案与最值型应用题 |

#### ALG-REASON 代数推理与恒等变形

| L3 课时 | L4 技能单元 |
|---|---|
| `identity` 恒等变形与求值 | `transform` 条件等式变形求值；`complete-square` 配方法求最值与非负性 |
| `proof` 代数推理与规律 | `pattern` 数式规律探究与归纳；`proof` 简单代数恒等式说明 |

### FUN 函数

#### FUN-VAR 变量之间的关系

| L3 课时 | L4 技能单元 |
|---|---|
| `representation` 变量关系的三种表示 | `table` 表格法读变量关系；`formula-graph` 关系式与图象互读 |
| `change` 变化过程分析 | `graph-read` 图象变化趋势与分段解读 |

#### FUN-CON 函数概念与表示

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 函数概念 | `concept` 函数定义与自变量取值范围；`value` 函数值与对应关系 |
| `representation` 函数的表示方法 | `repr` 解析式/列表/图象三种表示转换 |

#### FUN-LIN 一次函数

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 正比例与一次函数概念 | `concept` 一次函数定义与参数意义 |
| `graph` 图象与性质 | `graph` 画图象与 k、b 对图象的影响；`property` 增减性与象限判断 |
| `expression` 表达式与应用 | `solve-k` 待定系数法求解析式；`word` 一次函数应用（分段计费、行程） |

#### FUN-INV 反比例函数

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 概念与解析式 | `concept` 反比例函数定义与 k 的意义；`solve-k` 待定系数法求解析式 |
| `graph` 图象与性质 | `graph` 双曲线图象、象限与增减性；`area` k 的几何意义（矩形/三角形面积） |
| `word` 反比例函数应用 | `word` 实际情境反比例建模 |

#### FUN-QUAD 二次函数

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 概念与解析式 | `concept` 二次函数定义与一般式；`forms` 顶点式/交点式/一般式互化 |
| `graph` 图象与性质 | `graph` 开口、对称轴与顶点；`transform` 图象平移规律；`property` 增减性与最值 |
| `app` 应用 | `max-min` 实际最值问题（利润、面积） |
| —（Derived 直挂 L2） | `mixed` 二次函数综合题 |

#### FUN-REL 函数与方程/不等式的关系

| L3 课时 | L4 技能单元 |
|---|---|
| `equation-link` 函数与方程 | `root-graph` 图象交点与方程的解；`discriminant-link` 交点个数与判别式 |
| `ineq-link` 函数与不等式 | `ineq-graph` 用图象解不等式（比较函数大小） |

#### FUN-APP 函数应用

| L3 课时 | L4 技能单元 |
|---|---|
| `model` 函数建模流程 | `choose-model` 识别变量关系选模型；`piecewise` 分段函数应用 |
| `optimize` 最值决策 | `optimize` 方案比较与最值决策 |

### GEO 图形与几何

#### GEO-3D 立体图形与展开/三视图入门

| L3 课时 | L4 技能单元 |
|---|---|
| `solid` 认识立体图形 | `classify` 棱柱、棱锥、圆柱、圆锥识别；`unfold` 展开图与折叠 |
| `view` 三视图入门 | `view` 简单几何体三视图 |

#### GEO-BASIC 基本平面图形（线、角、多边形初识）

| L3 课时 | L4 技能单元 |
|---|---|
| `line` 直线、射线与线段 | `line` 线段性质与中点计算 |
| `angle` 角 | `angle` 角的度量、比较与角平分线 |
| `polygon` 多边形初识 | `polygon` 多边形边、角与对角线初步 |

#### GEO-PAR 相交线与平行线

| L3 课时 | L4 技能单元 |
|---|---|
| `intersect` 相交线 | `vertical` 对顶角与邻补角；`perpendicular` 垂直与点到直线距离 |
| `parallel` 平行线 | `judge` 平行线判定；`property` 平行线性质求角 |
| `angle-calc` 角度计算综合 | `angle-calc` 拐角/折线模型角度计算 |

#### GEO-TRI 三角形与全等

| L3 课时 | L4 技能单元 |
|---|---|
| `property` 三角形边角性质 | `side` 三角形三边关系；`angle` 内角和与外角 |
| `congruent` 全等三角形 | `judge` 全等判定（SSS/SAS/ASA/AAS/HL）；`use` 用全等证边等、角等 |
| `special` 特殊三角形 | `isosceles` 等腰三角形性质与判定；`right` 直角三角形性质 |

#### GEO-AX 轴对称

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 轴对称图形 | `concept` 轴对称识别与对称轴；`property` 轴对称性质（对应点连线） |
| `app` 轴对称应用 | `fold` 折叠问题；`shortest` 最短路径（将军饮马） |

#### GEO-PYTH 勾股定理

| L3 课时 | L4 技能单元 |
|---|---|
| `theorem` 勾股定理 | `compute` 已知两边求第三边；`converse` 逆定理判定直角 |
| `app` 勾股定理应用 | `app` 实际测量与展开图最短路径；`grid` 网格与坐标中的勾股 |

#### GEO-COORD 平面直角坐标系与位置

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 坐标系与点的坐标 | `coord` 各象限点坐标特征；`symmetry` 对称点坐标 |
| `app` 坐标应用 | `distance` 坐标求线段长与图形面积；`position` 位置确定（方位角+距离） |

#### GEO-TRANS 平移与旋转

| L3 课时 | L4 技能单元 |
|---|---|
| `translate` 平移 | `translate-concept` 平移性质；`translate-coord` 坐标系中的平移 |
| `rotate` 旋转 | `rotate-concept` 旋转性质与中心对称；`rotate-coord` 旋转坐标计算 |
| `construct` 作图 | `construct` 平移、旋转作图 |

#### GEO-QUAD 平行四边形

| L3 课时 | L4 技能单元 |
|---|---|
| `property` 平行四边形性质 | `property` 边、角、对角线性质 |
| `judge` 平行四边形判定 | `judge` 平行四边形判定方法 |
| `midline` 中位线与综合 | `midline` 三角形中位线定理；`proof` 平行四边形证明综合 |

#### GEO-SQ 特殊平行四边形

| L3 课时 | L4 技能单元 |
|---|---|
| `rect` 矩形 | `rect` 矩形性质与判定 |
| `rhombus` 菱形 | `rhombus` 菱形性质与判定 |
| `square` 正方形 | `square` 正方形性质与判定；`mixed` 特殊四边形综合 |

#### GEO-SIM 图形的相似

| L3 课时 | L4 技能单元 |
|---|---|
| `ratio` 比例线段 | `ratio` 比例性质与平行线分线段成比例 |
| `similar` 相似三角形 | `judge` 相似判定；`property` 相似性质（周长比、面积比）；`model` A 字/X 字等相似模型 |
| `app` 相似应用 | `app` 测高测距；`homothety` 位似 |

#### GEO-PROOF 几何证明（推理格式）

| L3 课时 | L4 技能单元 |
|---|---|
| `format` 证明格式 | `format` 命题、定理与书写规范；`chain` 执因索果/执果索因推理链 |
| `method` 证明方法 | `aux` 常见辅助线（倍长中线、截长补短）；`comprehensive` 综合证明题 |

#### GEO-TRIG 锐角三角函数

| L3 课时 | L4 技能单元 |
|---|---|
| `concept` 三角函数定义 | `definition` 正弦、余弦、正切的定义；`special` 特殊角三角函数值 |
| `solve` 解直角三角形 | `solve` 知边求角、知角求边 |
| `app` 三角函数应用 | `elevation` 仰角、俯角测高；`slope` 坡度与方位角问题 |

#### GEO-CIRC 圆

| L3 课时 | L4 技能单元 |
|---|---|
| `property` 圆的基本性质 | `chord` 垂径定理；`angle` 圆心角与圆周角定理 |
| `position` 与圆有关的位置关系 | `point-line` 点、直线与圆的位置关系；`tangent` 切线性质与判定 |
| `calc` 圆中计算 | `arc` 弧长与扇形面积；`shadow` 阴影面积综合 |

#### GEO-PROJ 投影与视图

| L3 课时 | L4 技能单元 |
|---|---|
| `project` 投影 | `parallel` 平行投影与中心投影 |
| `view` 三视图 | `view-draw` 画与读三视图；`restore` 由三视图还原几何体与计算 |

### STP 统计与概率

#### STP-COL 数据的收集与表示

| L3 课时 | L4 技能单元 |
|---|---|
| `collect` 数据收集 | `survey` 普查与抽样调查的选择；`sample` 样本代表性与总体估计 |
| `chart` 统计图表 | `chart-read` 条形/折线/扇形图读取；`chart-draw` 频数直方图制作 |

#### STP-ANA 数据的分析（集中/离散）

| L3 课时 | L4 技能单元 |
|---|---|
| `center` 集中趋势 | `mean` 平均数与加权平均数；`median-mode` 中位数与众数 |
| `spread` 离散程度 | `variance` 方差计算与意义；`decision` 用统计量做比较决策 |

#### STP-PR1 频率与概率初步

| L3 课时 | L4 技能单元 |
|---|---|
| `frequency` 频率稳定性 | `frequency` 用频率估计概率 |
| `prob` 等可能事件概率 | `classical` 古典概型计算；`geometric` 几何概型初步 |

#### STP-PR2 概率的进一步认识

| L3 课时 | L4 技能单元 |
|---|---|
| `multi` 两步及以上概率 | `tree` 树状图与列表法；`with-without` 放回与不放回辨析 |
| `app` 概率应用 | `fairness` 游戏公平性判断与修改；`estimate` 模拟试验与频率估计 |

#### STP-APP 统计决策与图表综合

| L3 课时 | L4 技能单元 |
|---|---|
| `combine` 图表综合 | `multi-chart` 多图表信息互补计算；`complete-chart` 补全统计图 |
| `decision` 统计决策 | `decision` 样本估计总体与方案评价 |

### MOD 数学建模

#### MOD-EQ 方程/不等式建模

| L3 课时 | L4 技能单元 |
|---|---|
| `model` 建模流程 | `extract` 从情境提取等量/不等关系；`build` 设元并列方程（组）/不等式 |
| `verify` 解模与检验 | `verify` 解的合理性检验与作答 |

#### MOD-FUN 函数建模

| L3 课时 | L4 技能单元 |
|---|---|
| `fit` 模型选择与拟合 | `choose` 从数据/图象选择函数模型；`params` 确定参数并解释意义 |
| `predict` 预测与决策 | `predict` 用模型预测与比较方案 |

#### MOD-GEO 几何度量建模

| L3 课时 | L4 技能单元 |
|---|---|
| `measure` 间接测量 | `similar-measure` 相似测高测距建模；`trig-measure` 三角函数测量建模 |
| `optimize` 几何优化 | `path` 最短路径建模 |

#### MOD-STA 统计建模

| L3 课时 | L4 技能单元 |
|---|---|
| `infer` 样本推断 | `estimate` 样本估计总体建模 |
| `compare` 比较与评价 | `compare` 多指标比较决策 |

#### MOD-PRJ 综合与实践课题

| L3 课时 | L4 技能单元 |
|---|---|
| `project` 课题实践 | `design` 方案设计与数据收集计划；`report` 结论表达与反思 |

---

## 5. 覆盖声明

L2 覆盖课标领域 + 函数单列 + 中考专题。  
L3/L4：全部 43 个非 ZKS L2 已展开（§4b：104 课时 + 181 技能单元，另含 §4 ALG-QUAD 范例 4 课时 + 9 技能单元）；ZKS 专题为引用型节点，不展开。

---

## 6. CrossSubject 跨学科边 `[仅架构占位]`

边类型 `CrossSubject`：跨 Subject 的依赖/支撑（与 DOMAIN_MODEL KnowledgeEdge 增补一致）。  
**首个范例（不建内容）：** 物理·滑动变阻器电压分析 ←依赖→ 数学·分式恒等变形（`ALG-FRAC` 相关 L4）。  
Phase 1 仅启用 `sz_junior_math`，不建跨学科内容与派发。
