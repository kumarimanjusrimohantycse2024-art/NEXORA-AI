import type { AgentListResponse } from "../types/agent";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

export async function fetchAgents(signal?: AbortSignal): Promise<AgentListResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/agents`, { signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new Error(
      `Could not reach the NEXORA API at ${API_BASE_URL}. Start the backend and try again.`,
    );
  }

  if (!response.ok) {
    throw new Error(`The NEXORA API returned an error (${response.status}).`);
  }
  return (await response.json()) as AgentListResponse;
}
