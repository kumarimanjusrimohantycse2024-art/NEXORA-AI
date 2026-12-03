export type MissionStatus =
  | "pending"
  | "planning"
  | "executing"
  | "completed"
  | "failed"
  | "cancelled";

export type SubtaskStatus = "pending" | "running" | "completed" | "failed" | "cancelled";

export interface IntentAnalysis {
  category: string;
  detected_categories: string[];
  extracted_requirements: string[];
  complexity: "low" | "medium" | "high";
  required_capabilities: string[];
}

export interface AgentTaskResult {
  agent_id: string;
  execution_mode: "deterministic" | "provider";
  content: string;
  created_at: string;
}

export interface PlannedSubtask {
  id: string;
  title: string;
  description: string;
  agent_id: string;
  dependencies: string[];
  status: SubtaskStatus;
  result: AgentTaskResult | null;
  error: string | null;
}

export interface Mission {
  id: string;
  goal: string;
  status: MissionStatus;
  created_at: string;
  updated_at: string;
  intent: IntentAnalysis;
  requirements: string[];
  selected_agents: string[];
  subtasks: PlannedSubtask[];
  dependencies: { task_id: string; depends_on: string }[];
  progress: number;
  execution_mode: "not_started" | "deterministic" | "provider";
  result: {
    execution_mode: "deterministic" | "provider";
    provider_status: "configured" | "provider_not_configured";
    summary: string;
    task_results: AgentTaskResult[];
    created_at: string;
  } | null;
  errors: string[];
}

export interface MissionListResponse {
  missions: Mission[];
  total: number;
}

export interface MissionMessage {
  id: string;
  mission_id: string;
  sender_agent: string;
  recipient_agent: string;
  message_type:
    | "task_assignment"
    | "task_completion"
    | "progress_update"
    | "agent_question"
    | "result_sharing"
    | "error_report";
  content: string;
  timestamp: string;
}

export interface MissionMessagesResponse {
  mission_id: string;
  messages: MissionMessage[];
  total: number;
}

export interface OrchestratorStatus {
  status: "ready";
  execution_mode: "deterministic" | "provider";
  provider_status: "configured" | "provider_not_configured";
  provider_name: string | null;
  max_execution_steps: number;
  max_concurrent_tasks: number;
  mission_timeout_seconds: number;
}
