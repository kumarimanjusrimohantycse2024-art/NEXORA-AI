interface PagesFunctionEnvironment {
  NEXORA_BACKEND_ORIGIN?: string;
}

interface PagesFunctionContext {
  request: Request;
  env: PagesFunctionEnvironment;
}

export async function onRequest({
  request,
  env,
}: PagesFunctionContext): Promise<Response> {
  let backend: URL;
  try {
    backend = new URL(env.NEXORA_BACKEND_ORIGIN ?? "");
  } catch {
    return unavailable();
  }
  if (
    backend.protocol !== "https:" ||
    backend.username ||
    backend.password ||
    backend.pathname !== "/" ||
    backend.search ||
    backend.hash
  ) {
    return unavailable();
  }

  const incoming = new URL(request.url);
  const target = new URL(`${incoming.pathname}${incoming.search}`, backend.origin);
  try {
    const upstreamRequest = new Request(target, request);
    upstreamRequest.headers.delete("host");
    upstreamRequest.headers.delete("cf-connecting-ip");
    upstreamRequest.headers.delete("x-forwarded-for");
    return await fetch(upstreamRequest);
  } catch {
    return new Response(
      JSON.stringify({
        detail: {
          code: "backend_unavailable",
          message: "The NEXORA backend is temporarily unavailable.",
        },
      }),
      {
        status: 502,
        headers: { "Content-Type": "application/json" },
      },
    );
  }
}

function unavailable(): Response {
  return new Response(
    JSON.stringify({
      detail: {
        code: "backend_not_configured",
        message: "The NEXORA backend has not been configured.",
      },
    }),
    {
      status: 503,
      headers: { "Content-Type": "application/json" },
    },
  );
}
