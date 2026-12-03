"""Start the CheetCode backend: `python -m cheetcode` (from the backend/ directory)."""
import asyncio
import logging
import random
import time
from http import HTTPStatus
from typing import Optional

import websockets
from websockets.datastructures import Headers

from cheetcode.config import Settings
from cheetcode.problems import ProblemBank
from cheetcode.rooms import Room, RoomRegistry
from cheetcode.runner.runner import runner_from_settings
from cheetcode.server import Server

log = logging.getLogger("cheetcode")

HealthResponse = tuple[HTTPStatus, list[tuple[str, str]], bytes]


async def health_check(path: str, request_headers: Headers) -> Optional[HealthResponse]:
    """Answer `GET /healthz` over plain HTTP, for the host's health check. Every other
    request goes on to the WebSocket handshake."""
    if path == "/healthz":
        return HTTPStatus.OK, [("Content-Type", "text/plain")], b"ok\n"
    return None


async def serve(settings: Settings) -> None:
    problems = ProblemBank.load(settings.problems_path)
    runner = runner_from_settings(settings)
    rng = random.Random()
    registry = RoomRegistry(
        lambda room_id: Room(room_id, settings, problems, runner, rng, time.time)
    )
    server = Server(settings, registry)

    origins = None
    if settings.allowed_origins is not None:
        # None in the list admits clients that send no Origin header (non-browsers).
        origins = [*settings.allowed_origins, None]

    async with websockets.serve(server.handle, settings.host, settings.port,
                                origins=origins, max_size=settings.max_message_bytes,
                                process_request=health_check):
        log.info("Running on ws://%s:%s", settings.host, settings.port)
        await asyncio.Future()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(serve(Settings.from_env()))


if __name__ == "__main__":
    main()
