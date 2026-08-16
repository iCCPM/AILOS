/**
 * Command stubs — Web may only propose commands (T-W1).
 * Bodies stay thin until backend TPs land.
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
