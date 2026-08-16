/**
 * Student-facing Chinese labels (PRODUCT_MODEL §7a).
 * Technical IDs stay in data layer; UI must not render them as primary copy.
 */

export const ERROR_TYPE_ZH: Record<string, string> = {
  Knowledge: "概念性错误",
  Calculation: "计算性错误",
  Reading: "审题性错误",
  Careless: "粗心错误",
  Logic: "逻辑性错误",
  Method: "方法性错误",
  Expression: "表达性错误",
  Transfer: "迁移性错误",
};

export const MISTAKE_STATE_ZH: Record<string, string> = {
  Detected: "已发现",
  OcrDone: "已识别",
  Classified: "已分类",
  VariantScheduled: "变式已安排",
  Reassessed: "已复测",
  Resolved: "已闭环",
  Recurring: "再次出现",
  Disputed: "待确认",
};

export const TASK_TYPE_ZH: Record<string, string> = {
  Recall: "复习（提取练习）",
  New: "新学",
  Transfer: "迁移练习",
  Reassessment: "再评",
  MistakeReview: "错题复看",
};

export const CONSTRAINT_TYPE_ZH: Record<string, string> = {
  Forgetting: "抗遗忘",
  Knowledge: "知识缺口",
  Time: "时间",
  Attention: "注意力",
  Exam: "考试临近",
  Skill: "能力缺口",
};

export const BUFFER_ZH: Record<
  string,
  { name: string; blurb: string; colorZh: Record<string, string> }
> = {
  Forgetting: {
    name: "抗遗忘缓冲",
    blurb: "保护已经学会的内容，别让该复习的溜走。",
    colorZh: { Green: "从容", Yellow: "要紧", Red: "急需回看" },
  },
  Review: {
    name: "复习缓冲",
    blurb: "给提取练习留出空间，避免被新课挤掉。",
    colorZh: { Green: "从容", Yellow: "要紧", Red: "急需回看" },
  },
  Schedule: {
    name: "日程缓冲",
    blurb: "应对作业爆满、临时占用等时间冲击。",
    colorZh: { Green: "从容", Yellow: "要紧", Red: "急需回看" },
  },
  Exam: {
    name: "考试缓冲",
    blurb: "考前留给综合与再评的保护区。",
    colorZh: { Green: "从容", Yellow: "要紧", Red: "急需回看" },
  },
};

/** Display names for known L4 nodes (student view). */
export const KP_NAME_ZH: Record<string, string> = {
  "ALG-QUAD-L4-concept": "概念与一般形式",
  "ALG-QUAD-L4-complete-square": "配方法",
  "ALG-QUAD-L4-formula": "求根公式",
  "ALG-QUAD-L4-factor": "因式分解法",
  "ALG-QUAD-L4-disc": "判别式",
  "ALG-QUAD-L4-vieta": "根与系数关系",
  "ALG-QUAD-L4-graph": "图象联系",
  "ALG-QUAD-L4-word": "应用题建模",
  "ALG-QUAD-L4-mixed": "综合题",
};

export const SUBJECT_ZH: Record<string, string> = {
  Mathematics: "数学",
  Chinese: "语文",
  English: "英语",
  Physics: "物理",
  Chemistry: "化学",
};

export const EXAM_ZH: Record<string, string> = {
  shenzhen_zhongkao: "深圳中考",
  guangdong_gaokao: "广东高考",
};

/** AI Constitution personas (AI_ARCHITECTURE §2) — settings / tutor display. */
export const AI_ROLE_ZH: Record<string, string> = {
  Teacher: "讲解",
  Coach: "教练",
  Examiner: "命题",
  Planner: "规划",
  Companion: "陪伴",
  Psychologist: "心理关怀",
};

/** Phase 0.6 capability domains (AI_ARCHITECTURE §2.9). */
export const AI_CAPABILITY_ZH: Record<string, string> = {
  Diagnosing: "诊断",
  Reviewing: "审题",
  Generating: "出题",
  Curating: "选题",
  "OCR Analysis": "识图",
};

export function kpLabel(id: string): string {
  return KP_NAME_ZH[id] ?? "相关技能";
}

export function errorTypeLabel(code: string | null): string {
  if (!code) return "未分类";
  return ERROR_TYPE_ZH[code] ?? "未分类";
}

export function mistakeStateLabel(code: string): string {
  return MISTAKE_STATE_ZH[code] ?? "进行中";
}

export function taskTypeLabel(code: string): string {
  return TASK_TYPE_ZH[code] ?? "学习任务";
}

export function constraintLabel(code: string): string {
  return CONSTRAINT_TYPE_ZH[code] ?? "当前重点";
}

export function aiRoleLabel(role: string): string {
  return AI_ROLE_ZH[role] ?? role;
}

/** Null/empty capability → dialogue-only route. */
export function aiCapabilityLabel(capability: string | null | undefined): string {
  if (capability == null || !String(capability).trim()) return "对话";
  return AI_CAPABILITY_ZH[capability] ?? capability;
}
