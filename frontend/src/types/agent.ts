export type AgentIcon =
  | "network"
  | "compass"
  | "sparkles"
  | "code"
  | "book-open"
  | "message-circle"
  | "chart-no-axes-combined"
  | "shield-check";

export interface AgentProfile {
  id: string;
  name: string;
  role: string;
  description: string;
  capabilities: string[];
  status: "configured";
  icon: AgentIcon;
  system_instruction: string;
}

export interface AgentListResponse {
  agents: AgentProfile[];
  total: number;
}
