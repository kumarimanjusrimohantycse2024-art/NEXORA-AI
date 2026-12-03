import { proxyBackendRequest } from "../../worker/proxy";

interface PagesFunctionContext {
  request: Request;
  env: { NEXORA_BACKEND_ORIGIN?: string };
}

export async function onRequest({
  request,
  env,
}: PagesFunctionContext): Promise<Response> {
  return proxyBackendRequest(request, env);
}
