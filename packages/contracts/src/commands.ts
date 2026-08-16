/**
 * Command stubs — Web may only propose commands (T-W1).
 * Field names align with backend handlers (TP-06 / TP-19).
 */

export interface StartNextActionCommand {
  command_type: "StartNextAction";
  student_id: string;
  plan_item_id: string | null;
}

export interface OpenMistakeCommand {
  command_type: "OpenMistake";
  student_id: string;
  mistake_id: string;
}

export interface SendCompanionMessageCommand {
  command_type: "SendCompanionMessage";
  student_id: string;
  text: string;
}

/** TP-19 Teacher — text teaching; mastery_touched always false. */
export interface RequestTeachingCommand {
  command_type: "RequestTeaching";
  student_id: string;
  topic: string;
  knowledge_point_ids: string[];
  twin_summary?: Record<string, unknown>;
}

/** TP-19 Teacher — image teaching via OCR Analysis; low confidence → Dispute. */
export interface RequestImageTeachingCommand {
  command_type: "RequestImageTeaching";
  student_id: string;
  image_ref: string;
  knowledge_point_ids?: string[];
}

/** TP-19 Examiner — bank-first select or AI Generating draft (not published). */
export interface RequestExamItemCommand {
  command_type: "RequestExamItem";
  student_id: string;
  knowledge_point_ids: string[];
  competency?: string;
  difficulty?: string;
}

export type AilosCommand =
  | StartNextActionCommand
  | OpenMistakeCommand
  | SendCompanionMessageCommand
  | RequestTeachingCommand
  | RequestImageTeachingCommand
  | RequestExamItemCommand;
