from __future__ import annotations

from collections.abc import Awaitable, Callable

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RequestProtectionMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        api_prefix: str,
        max_body_bytes: int,
        production: bool,
    ) -> None:
        self.app = app
        self.api_prefix = api_prefix
        self.max_body_bytes = max_body_bytes
        self.production = production

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {name.lower() for name, _ in headers}
                security_headers = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                ]
                if scope.get("path", "").startswith(self.api_prefix):
                    security_headers.append((b"cache-control", b"no-store"))
                if self.production:
                    security_headers.append(
                        (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                    )
                headers.extend(
                    (name, value)
                    for name, value in security_headers
                    if name not in existing
                )
                message["headers"] = headers
            await send(message)

        request_method = scope.get("method", "GET").upper()
        request_path = scope.get("path", "")
        is_limited_write = (
            request_path.startswith(self.api_prefix)
            and request_method in {"POST", "PUT", "PATCH", "DELETE"}
        )
        if not is_limited_write:
            await self.app(scope, receive, send_with_security_headers)
            return

        content_length = next(
            (
                value
                for name, value in scope.get("headers", [])
                if name.lower() == b"content-length"
            ),
            None,
        )
        if content_length is not None:
            try:
                declared_length = int(content_length)
            except ValueError:
                declared_length = -1
            if declared_length < 0:
                await self._send_error(send_with_security_headers, 400, "Invalid request.")
                return
            if declared_length > self.max_body_bytes:
                await self._send_error(
                    send_with_security_headers,
                    413,
                    "Request body is too large.",
                )
                return

        messages: list[Message] = []
        body_size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] == "http.request":
                body_size += len(message.get("body", b""))
                if body_size > self.max_body_bytes:
                    await self._send_error(
                        send_with_security_headers,
                        413,
                        "Request body is too large.",
                    )
                    return
                messages.append(message)
                if not message.get("more_body", False):
                    break

        async def replay_receive() -> Message:
            if messages:
                return messages.pop(0)
            return await receive()

        await self.app(scope, replay_receive, send_with_security_headers)

    @staticmethod
    async def _send_error(
        send: Callable[[Message], Awaitable[None]],
        status_code: int,
        message: str,
    ) -> None:
        body = (
            f'{{"detail":{{"code":"request_rejected","message":"{message}"}}}}'
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
