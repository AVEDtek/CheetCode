import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@dataclass(frozen=True)
class Settings:
    host: str = "0.0.0.0"
    port: int = 8765
    # Browser origins allowed to connect, e.g. ("https://cheetcode.example",).
    # None allows any origin, which is what local development needs.
    allowed_origins: Optional[tuple[str, ...]] = None

    briefing_seconds: int = 30
    coding_seconds: int = 300
    turn_seconds: int = 30
    voting_seconds: int = 120

    min_players: int = 3
    max_players: int = 5
    max_username_length: int = 20
    max_message_bytes: int = 64 * 1024

    runner_timeout_seconds: float = 5.0
    # The runner service that runs player code (see cheetcode/runner/service.py), and
    # the token it expects. Without a URL, code runs on this host: development only.
    runner_url: Optional[str] = None
    runner_token: Optional[str] = field(default=None, repr=False)
    # How long to wait on the runner service before telling the player to try again.
    runner_request_timeout_seconds: float = 20.0
    problems_path: Path = DATA_DIR / "problems.json"

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        defaults = cls()
        origins = env.get("CHEETCODE_ALLOWED_ORIGINS")
        runner_url = env.get("CHEETCODE_RUNNER_URL") or None
        runner_token = env.get("CHEETCODE_RUNNER_TOKEN") or None
        if runner_url and not runner_token:
            raise ValueError("CHEETCODE_RUNNER_URL is set but CHEETCODE_RUNNER_TOKEN is not")

        def seconds(name: str, default: int) -> int:
            return int(env.get(f"CHEETCODE_{name}_SECONDS", default))

        return cls(
            host=env.get("HOST", defaults.host),
            port=int(env.get("PORT", defaults.port)),
            allowed_origins=tuple(o.strip() for o in origins.split(",")) if origins else None,
            briefing_seconds=seconds("BRIEFING", defaults.briefing_seconds),
            coding_seconds=seconds("CODING", defaults.coding_seconds),
            turn_seconds=seconds("TURN", defaults.turn_seconds),
            voting_seconds=seconds("VOTING", defaults.voting_seconds),
            runner_url=runner_url,
            runner_token=runner_token,
            runner_request_timeout_seconds=float(env.get(
                "CHEETCODE_RUNNER_REQUEST_TIMEOUT_SECONDS", defaults.runner_request_timeout_seconds)),
        )
