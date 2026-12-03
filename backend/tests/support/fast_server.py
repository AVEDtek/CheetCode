"""The real server with phases shortened to seconds, for timer-driven tests:
`python -m support.fast_server` with tests/ on the path (see conftest.py)."""
import asyncio
import dataclasses
import logging

from cheetcode.__main__ import serve
from cheetcode.config import Settings

BRIEFING_SECONDS, TURN_SECONDS, CODING_SECONDS, VOTING_SECONDS = 2, 1, 3, 2


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = dataclasses.replace(
        Settings.from_env(),
        briefing_seconds=BRIEFING_SECONDS, turn_seconds=TURN_SECONDS,
        coding_seconds=CODING_SECONDS, voting_seconds=VOTING_SECONDS,
    )
    asyncio.run(serve(settings))


if __name__ == "__main__":
    main()
