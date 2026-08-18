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
  Homework: "校内作业",
  Rest: "休息",
  set_goal: "设定目标",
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
  Collecting: "采集抽取",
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

/**
 * Settings center field labels (TP-35).
 * Technical IDs stay in data/API; UI uses 「中文」 or 「中文（english）」.
 */
export const SETTINGS_FIELD_ZH: Record<string, string> = {
  display_name: "显示名",
  provider: "厂商（provider）",
  model_id: "模型 ID（model_id）",
  endpoint: "接口地址（endpoint）",
  api_key: "API 密钥（api_key）",
  max_concurrent: "最大并发（max_concurrent）",
  request_interval_seconds: "请求间隔秒数（request_interval_seconds）",
  max_urls_per_run: "每轮最大 URL 数（max_urls_per_run）",
  enabled: "是否启用（enabled）",
  idle_start: "空闲开始（idle start）",
  idle_end: "空闲结束（idle end）",
  idle_label: "空闲窗标签（idle label）",
  fetcher_mode: "抓取模式（fetcher_mode）",
  enabled_subjects: "启用学科（enabled_subjects）",
  target_exam: "目标考试（target_exam）",
  stage: "学段（stage）",
  content_packs_enabled: "启用内容包（content_packs_enabled）",
  weekly_budget_minutes: "每周预算分钟（weekly_budget_minutes）",
  exam_priority_hours: "考试优先窗口小时（exam_priority_hours）",
  homework_due_hours: "作业到期窗口小时（homework_due_hours）",
};

/** Fetcher mode enum — storage stays stub/httpx. */
export const FETCHER_MODE_ZH: Record<string, string> = {
  stub: "桩模式（stub）",
  httpx: "HTTP 抓取（httpx）",
};

/** Boolean option display for settings selects. */
export const SETTINGS_BOOL_ZH: Record<string, string> = {
  true: "启用",
  false: "停用",
};

export const STAGE_ZH: Record<string, string> = {
  junior_7_9: "初中七至九年级",
  senior_10_12: "高中十至十二年级",
};

export const CONTENT_PACK_ZH: Record<string, string> = {
  sz_junior_math: "深圳初中数学",
};

export function settingsFieldLabel(key: string): string {
  return SETTINGS_FIELD_ZH[key] ?? key;
}

export function fetcherModeLabel(mode: string): string {
  return FETCHER_MODE_ZH[mode] ?? mode;
}

export function settingsBoolLabel(value: boolean): string {
  return SETTINGS_BOOL_ZH[value ? "true" : "false"] ?? String(value);
}

export function subjectLabel(code: string): string {
  return SUBJECT_ZH[code] ?? code;
}

export function examLabel(code: string): string {
  return EXAM_ZH[code] ?? code;
}

export function stageLabel(code: string): string {
  return STAGE_ZH[code] ?? code;
}

export function contentPackLabel(code: string): string {
  return CONTENT_PACK_ZH[code] ?? code;
}

const SOURCE_LAYER_ZH: Record<string, string> = {
  official: "官方题库",
  student: "学生上传",
  internet: "互联网采集",
  ai: "AI 生成",
};

const ITEM_KIND_ZH: Record<string, string> = {
  multiple_choice: "选择题",
  fill_blank: "填空题",
  open: "解答题",
  unknown: "未解析",
};

const DIFFICULTY_BAND_ZH: Record<string, string> = {
  easy: "较易",
  medium: "中等",
  hard: "较难",
  unknown: "未知",
};

const INVENTORY_STATUS_ZH: Record<string, string> = {
  pending: "待入库",
  published: "已入库",
  rejected: "已拒绝",
};

export function sourceLayerLabel(code: string): string {
  return SOURCE_LAYER_ZH[code] ?? code;
}

export function itemKindLabel(code: string): string {
  return ITEM_KIND_ZH[code] ?? code;
}

export function difficultyBandLabel(code: string): string {
  return DIFFICULTY_BAND_ZH[code] ?? code;
}

export function inventoryStatusLabel(code: string): string {
  return INVENTORY_STATUS_ZH[code] ?? code;
}
