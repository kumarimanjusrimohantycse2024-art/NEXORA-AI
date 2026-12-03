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
  assumptions: string[];
  caveats: string[];
  unsupported_claims: string[];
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
  conversation_id: string | null;
  status: MissionStatus;
  created_at: string;
  updated_at: string;
  intent: IntentAnalysis;
  requirements: string[];
  selected_agents: string[];
  subtasks: PlannedSubtask[];
  dependencies: { task_id: string; depends_on: string }[];
  progress: number;
  planning_mode: "rules" | "provider";
  execution_mode: "not_started" | "deterministic" | "provider";
  result: {
    execution_mode: "deterministic" | "provider";
    provider_status: "configured" | "provider_not_configured";
    summary: string;
    task_results: AgentTaskResult[];
    completed_work: string[];
    partial_work: string[];
    unresolved_issues: string[];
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
    | "error_report"
    | "mission_planned"
    | "synthesis";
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
  execution_mode: "rules" | "provider";
  provider_status: "configured" | "provider_not_configured" | "configuration_error";
  provider_name: string | null;
  model_name: string | null;
  provider_message: string;
  max_execution_steps: number;
  max_concurrent_tasks: number;
  mission_timeout_seconds: number;
  model_call_timeout_seconds: number;
  max_model_calls_per_mission: number;
  max_model_tokens_per_mission: number;
  max_model_output_tokens: number;
}

export interface Conversation {
  id: string;
  title: string;
  status: "active" | "completed" | "failed";
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  mission_id: string | null;
  role: "user" | "assistant";
  agent_id: string | null;
  content: string;
  status: "pending" | "completed" | "failed";
  error_code: string | null;
  created_at: string;
}

export interface ConversationListResponse {
  conversations: Conversation[];
  total: number;
}

export interface ConversationMessagesResponse {
  conversation_id: string;
  messages: ConversationMessage[];
  total: number;
}

export interface ConversationTurnResponse {
  conversation_id: string;
  user_message: ConversationMessage;
  mission_id: string | null;
  status: "accepted" | "provider_not_configured";
}

export interface UsageSummary {
  total_calls: number;
  completed_calls: number;
  failed_calls: number;
  input_tokens: number;
  output_tokens: number;
  in_flight_reserved_tokens: number;
  max_calls_per_mission: number;
  max_tokens_per_mission: number;
}
