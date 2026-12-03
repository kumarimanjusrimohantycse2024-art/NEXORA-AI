import type { AgentListResponse } from "../types/agent";
import type { AuthSession } from "../types/auth";
import type {
  Conversation,
  ConversationListResponse,
  ConversationMessagesResponse,
  ConversationTurnResponse,
  Mission,
  MissionListResponse,
  MissionMessagesResponse,
  OrchestratorStatus,
  UsageSummary,
} from "../types/mission";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  (import.meta.env.DEV ? "http://localhost:8000/api" : "/api");

let csrfToken: string | null = null;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const headers = new Headers(init?.headers);
  if (
    init?.method &&
    !["GET", "HEAD", "OPTIONS"].includes(init.method.toUpperCase()) &&
    csrfToken
  ) {
    headers.set("X-CSRF-Token", csrfToken);
  }
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      credentials: "include",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new Error(
      `Could not reach the NEXORA API at ${API_BASE_URL}. Start the backend and try again.`,
    );
  }

  if (!response.ok) {
    if (response.status === 401 && csrfToken) {
      csrfToken = null;
      window.dispatchEvent(new Event("nexora:unauthorized"));
    }
    let message = `The NEXORA API returned an error (${response.status}).`;
    let code: string | undefined;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
      if (body.detail && typeof body.detail === "object") {
        if (typeof body.detail.message === "string") message = body.detail.message;
        if (typeof body.detail.code === "string") code = body.detail.code;
      }
    } catch {
      // Keep the generic HTTP error when the server does not return JSON.
    }
    throw new ApiError(message, response.status, code);
  }
  return (await response.json()) as T;
}

export async function register(email: string, password: string): Promise<AuthSession> {
  const session = await requestJson<AuthSession>("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  csrfToken = session.csrf_token;
  return session;
}

export async function login(email: string, password: string): Promise<AuthSession> {
  const session = await requestJson<AuthSession>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  csrfToken = session.csrf_token;
  return session;
}

export async function fetchCurrentUser(): Promise<AuthSession> {
  const session = await requestJson<AuthSession>("/auth/me");
  csrfToken = session.csrf_token;
  return session;
}

export async function logout(): Promise<void> {
  const headers = new Headers();
  if (csrfToken) headers.set("X-CSRF-Token", csrfToken);
  const response = await fetch(`${API_BASE_URL}/auth/logout`, {
    method: "POST",
    headers,
    credentials: "include",
  });
  if (!response.ok) {
    throw new ApiError("Could not sign out. Please try again.", response.status);
  }
  csrfToken = null;
}

export async function fetchAgents(signal?: AbortSignal): Promise<AgentListResponse> {
  return requestJson<AgentListResponse>("/agents", { signal });
}

export function fetchMissions(signal?: AbortSignal): Promise<MissionListResponse> {
  return requestJson<MissionListResponse>("/missions", { signal });
}

export function planMission(goal: string, agentIds: string[] = []): Promise<Mission> {
  return requestJson<Mission>("/missions/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(agentIds.length ? { goal, agent_ids: agentIds } : { goal }),
  });
}

export function executeMission(missionId: string): Promise<Mission> {
  return requestJson<Mission>(`/missions/${encodeURIComponent(missionId)}/execute`, {
    method: "POST",
  });
}

export function cancelMission(missionId: string): Promise<Mission> {
  return requestJson<Mission>(`/missions/${encodeURIComponent(missionId)}/cancel`, {
    method: "POST",
  });
}

export function fetchMissionMessages(
  missionId: string,
  signal?: AbortSignal,
): Promise<MissionMessagesResponse> {
  return requestJson<MissionMessagesResponse>(
    `/missions/${encodeURIComponent(missionId)}/messages`,
    { signal },
  );
}

export function fetchOrchestratorStatus(
  signal?: AbortSignal,
): Promise<OrchestratorStatus> {
  return requestJson<OrchestratorStatus>("/orchestrator/status", { signal });
}

export function fetchUsageSummary(signal?: AbortSignal): Promise<UsageSummary> {
  return requestJson<UsageSummary>("/usage", { signal });
}

export function fetchConversations(signal?: AbortSignal): Promise<ConversationListResponse> {
  return requestJson<ConversationListResponse>("/conversations", { signal });
}

export function createConversation(title?: string): Promise<Conversation> {
  return requestJson<Conversation>("/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(title ? { title } : {}),
  });
}

export function fetchConversationMessages(
  conversationId: string,
  signal?: AbortSignal,
): Promise<ConversationMessagesResponse> {
  return requestJson<ConversationMessagesResponse>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
    { signal },
  );
}

export function sendConversationMessage(
  conversationId: string,
  content: string,
  requestedAgentId: string,
): Promise<ConversationTurnResponse> {
  return requestJson<ConversationTurnResponse>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        content,
        requested_agent_id: requestedAgentId === "nexus" ? null : requestedAgentId,
      }),
    },
  );
}
