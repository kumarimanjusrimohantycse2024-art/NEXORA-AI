import asyncio

from app.core.middleware import RequestProtectionMiddleware


def test_chunked_request_body_is_rejected_at_configured_limit() -> None:
    sent = []
    incoming = iter(
        [
            {"type": "http.request", "body": b"123", "more_body": True},
            {"type": "http.request", "body": b"456", "more_body": False},
        ]
    )

    async def receive():
        return next(incoming)

    async def send(message):
        sent.append(message)

    async def app(_scope, _receive, _send):
        raise AssertionError("Oversized body reached the application.")

    middleware = RequestProtectionMiddleware(
        app,
        api_prefix="/api",
        max_body_bytes=5,
        production=False,
    )
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/missions/plan",
        "headers": [],
    }

    asyncio.run(middleware(scope, receive, send))

    assert sent[0]["status"] == 413
    assert b"Request body is too large." in sent[1]["body"]


def test_production_security_headers_are_added() -> None:
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    async def app(_scope, _receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = RequestProtectionMiddleware(
        app,
        api_prefix="/api",
        max_body_bytes=1024,
        production=True,
    )
    scope = {"type": "http", "method": "GET", "path": "/api/health", "headers": []}

    asyncio.run(middleware(scope, receive, send))

    headers = dict(sent[0]["headers"])
    assert headers[b"x-content-type-options"] == b"nosniff"
    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"strict-transport-security"].startswith(b"max-age=31536000")
    assert headers[b"cache-control"] == b"no-store"
