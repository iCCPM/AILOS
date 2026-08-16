# 深圳初中数学依赖图

**Status:** Phase 0.5 Canonical  
**权威边：** `Prerequisite`  
**节点 ID：** 见知识图谱 L2。

本图用于 Critical Learning Chain。不是教学进度表。

---

## 1. 强制最小链（验收夹具）

```text
ALG-EXP 整式
  → ALG-MUL 整式乘除/公式
  → ALG-FAC 因式分解
  → ALG-QUAD 一元二次方程
  → GEO-COORD 平面直角坐标系
  → FUN-LIN 一次函数
  → FUN-QUAD 二次函数
```

说明：

- `ALG-EXP → ALG-FAC` 中间必须经过乘除与公式（否则分解无运算对象）。夹具测试允许“整式（广义）→因式分解”为压缩路径，实现时用上表全路径。
- `ALG-QUAD → GEO-COORD → FUN-LIN → FUN-QUAD`：二次函数图象与坐标、一次函数经验是二次的前置；方程为二次函数与 x 轴交点的代数前置。
- 一次函数的代数前置还包括 `ALG-EQ1`、`FUN-VAR`；夹具链是**关键路径骨架**，不是全部祖先。

---

## 2. 数与代数主链

```text
ALG-RAT → ALG-EXP → ALG-MUL → ALG-FAC → ALG-FRAC
ALG-RAT → ALG-EQ1 → ALG-EQ2
ALG-EQ1 → ALG-INEQ
ALG-RAT → ALG-REAL → ALG-RAD
ALG-FAC + ALG-EQ1 + ALG-REAL → ALG-QUAD
ALG-MUL → ALG-REASON
ALG-EQ1 + ALG-EQ2 + ALG-INEQ + ALG-QUAD → ZKS-EQ
```

---

## 3. 函数主链

```text
ALG-EQ1 → FUN-VAR → FUN-CON
GEO-COORD + FUN-CON + ALG-EQ1 → FUN-LIN
FUN-CON + ALG-FRAC + GEO-COORD → FUN-INV
FUN-LIN + ALG-QUAD + GEO-COORD → FUN-QUAD
FUN-QUAD + ALG-QUAD → FUN-REL
FUN-LIN + FUN-INV + FUN-QUAD → FUN-APP
FUN-APP → ZKS-FUN
FUN-QUAD + GEO-*（选） → ZKS-CAP
```

---

## 4. 图形与几何主链

```text
GEO-3D → GEO-BASIC → GEO-PAR → GEO-TRI → GEO-PROOF
GEO-BASIC → GEO-AX
GEO-TRI + ALG-REAL → GEO-PYTH
GEO-BASIC + ALG-RAT → GEO-COORD
GEO-AX + GEO-TRI → GEO-TRANS
GEO-TRI + GEO-PAR + GEO-PROOF → GEO-QUAD → GEO-SQ
GEO-TRI + GEO-PROOF → GEO-SIM
GEO-PYTH + GEO-SIM → GEO-TRIG
GEO-TRI + GEO-PROOF + GEO-PYTH → GEO-CIRC
GEO-3D → GEO-PROJ
GEO-PROOF + GEO-SQ + GEO-CIRC → ZKS-PRF
GEO-CIRC + GEO-TRIG → ZKS-CIRC
GEO-TRANS + GEO-SQ → ZKS-DYN
```

---

## 5. 统计与概率 / 建模

```text
ALG-RAT → STP-COL → STP-ANA → STP-APP
ALG-RAT → STP-PR1 → STP-PR2
STP-APP → ZKS-STP
ALG-EQ1 → MOD-EQ
FUN-LIN → MOD-FUN
GEO-PYTH + GEO-TRIG → MOD-GEO
STP-ANA → MOD-STA
MOD-* → MOD-PRJ
```

---

## 6. 边的使用规则

- Planning 只读取 `Prerequisite`。
- `Contains`：L1 包含 L2，用于导航，不用于解锁。
- `Transfer`：如 一次函数斜率 ↔ 比例；用于变式，不替代前置。
- `Equivalent`：同一对象不同表征（表格/图象/解析式）。
- 禁止用章节顺序冒充 Prerequisite（北师大版先立体后有理数，不表示立体是有理数前置）。

---

## 7. 测试夹具

1. `ancestors(FUN-QUAD)` 必须包含 `ALG-EXP, ALG-FAC, ALG-QUAD, GEO-COORD, FUN-LIN`。
2. 仅掌握 `FUN-QUAD` 而 `ALG-FAC` 未掌握 → Knowledge Constraint 落在因式分解/方程，不得把 Drum 标成二次函数精修。
3. 图必须 DAG。
