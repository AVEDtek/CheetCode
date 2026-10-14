import asyncio
import json

import websockets


class Client:
    """A test player connected to the server.

    The server replies to some errors with plain text instead of JSON; those
    arrive as {"type": "text", "text": ...} so tests can match on them too.
    """

    def __init__(self, ws, name=None):
        self.ws = ws
        self.name = name

    @classmethod
    async def connect(cls, url, name=None):
        return cls(await websockets.connect(url), name)

    async def send(self, type_, **fields):
        await self.ws.send(json.dumps({"type": type_, **fields}))

    async def send_raw(self, text):
        await self.ws.send(text)

    async def _next(self, timeout):
        raw = await asyncio.wait_for(self.ws.recv(), timeout)
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            return {"type": "text", "text": raw}
        return msg if isinstance(msg, dict) else {"type": "text", "text": raw}

    async def expect(self, type_, timeout=5.0):
        """Return the next message of the given type, skipping any others."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise AssertionError(f"{self.name}: no {type_!r} message within {timeout}s")
            try:
                msg = await self._next(remaining)
            except asyncio.TimeoutError:
                raise AssertionError(f"{self.name}: no {type_!r} message within {timeout}s") from None
            if msg.get("type") == type_:
                return msg

    async def collect(self, seconds):
        """Return every message received in the next `seconds` seconds."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + seconds
        messages = []
        while (remaining := deadline - loop.time()) > 0:
            try:
                messages.append(await self._next(remaining))
            except asyncio.TimeoutError:
                break
        return messages

    async def close(self):
        await self.ws.close()
