import {
  proxyBackendRequest,
  type BackendProxyEnvironment,
} from "./proxy";

interface WorkerEnvironment extends BackendProxyEnvironment {
  ASSETS: {
    fetch(request: Request): Promise<Response>;
  };
}

export default {
  async fetch(
    request: Request,
    env: WorkerEnvironment,
  ): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (pathname === "/api" || pathname.startsWith("/api/")) {
      return proxyBackendRequest(request, env);
    }
    return env.ASSETS.fetch(request);
  },
};
