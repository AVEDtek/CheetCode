"""Rooms: who is connected, the game they are playing, and the clock that drives it.

Every change to a room happens while holding `room.lock`, including sending the
resulting messages, so handlers, the ticker and disconnects never interleave and
every client sees messages in the order the state changed.
"""
import asyncio
import logging
import random
import secrets
import string
from collections.abc import Iterable
from typing import Callable, Optional, Protocol

from cheetcode import protocol as p
from cheetcode.config import Settings
from cheetcode.game import views
from cheetcode.game.events import Event
from cheetcode.game.state import Game, GameError
from cheetcode.problems import ProblemBank
from cheetcode.runner.runner import Runner

log = logging.getLogger(__name__)


class Connection(Protocol):
    async def send(self, message: str) -> None: ...


class JoinRejected(Exception):
    """Shown to the player on the join form."""


class Room:
    def __init__(
        self,
        room_id: str,
        settings: Settings,
        problems: ProblemBank,
        runner: Runner,
        rng: random.Random,
        clock: Callable[[], float],
    ):
        self.id = room_id
        self._settings = settings
        self._problems = problems
        self._runner = runner
        self._rng = rng
        self._clock = clock

        self.members: dict[str, Connection] = {}  # join order; the first member is host
        self.game: Optional[Game] = None
        self.lock = asyncio.Lock()
        self.closed = False
        self._ticker: Optional[asyncio.Task] = None
        self._tests_running = False

    @property
    def host(self) -> Optional[str]:
        return next(iter(self.members), None)

    @property
    def is_empty(self) -> bool:
        return not self.members

    # --- Membership

    async def join(self, player_id: str, conn: Connection, *, creating: bool = False) -> None:
        async with self.lock:
            if self.closed:
                raise JoinRejected("Room does not exist")
            if self.game is not None:
                raise JoinRejected("Game in progress")
            if player_id in self.members:
                raise JoinRejected("Username already taken in room")
            if len(self.members) >= self._settings.max_players:
                raise JoinRejected("Room is full")

            self.members[player_id] = conn
            if creating:
                self._runner.warm_up()
                await _send(conn, p.RoomCreated(room_id=self.id, player_id=player_id,
                                                **self._limits()))
            else:
                await _send(conn, p.RoomJoined(room_id=self.id, player_id=player_id,
                                               player_list=list(self.members), **self._limits()))
                await self._broadcast(p.RoomPlayersUpdate(player_list=list(self.members)))

    async def leave(self, player_id: str) -> None:
        async with self.lock:
            if self.members.pop(player_id, None) is None:
                return
            events = self.game.remove_player(player_id) if self.game else []
            if self.members:
                await self._broadcast(p.RoomPlayersUpdate(player_list=list(self.members)))
            await self._publish(events)
            self._stop_ticker_if_over()

    async def close(self) -> None:
        async with self.lock:
            self.closed = True
            if self._ticker:
                self._ticker.cancel()

    # --- Game actions (player_id always comes from the connection's session)

    async def start_game(self, player_id: str) -> None:
        async with self.lock:
            if player_id != self.host:
                raise GameError("not-host", "Only the host can start the game")
            if self.game is not None:
                raise GameError("already-started", f"Game already started in room: {self.id}")
            self.game = Game(list(self.members), self._problems.pick(self._rng),
                             self._settings, self._rng, self._clock)
            log.info("Game in room %s started", self.id)
            self._runner.warm_up()
            await self._publish(self.game.begin())
            self._ticker = asyncio.create_task(self._tick_every_second())

    async def set_ready(self, player_id: str) -> None:
        await self._apply(lambda game: game.set_ready(player_id))

    async def edit_code(self, player_id: str, code: str) -> None:
        await self._apply(lambda game: game.edit_code(player_id, code))

    async def send_chat(self, player_id: str, message: str, timestamp) -> None:
        await self._apply(lambda game: game.send_chat(player_id, message, timestamp))

    async def cast_vote(self, player_id: str, target: str) -> None:
        await self._apply(lambda game: game.cast_vote(player_id, target))

    async def run_tests(self, player_id: str, conn: Connection) -> None:
        async with self.lock:
            game = self._require_game()
            if self._tests_running:
                raise GameError("tests-running", "Tests are already running")
            code = game.code_for_test_run(player_id)
            self._tests_running = True

        # The run takes up to several seconds (longer if the runner service is slow);
        # don't block the room meanwhile. The runner reports its own failures as a
        # failed run, so the game carries on whatever happens to it.
        try:
            report = await asyncio.to_thread(
                self._runner, code, game.problem, self._settings.runner_timeout_seconds)
        finally:
            self._tests_running = False

        async with self.lock:
            if report.all_passed and self.game is game:
                events = game.submit_solution(player_id, code)
                if events:  # still coding: this run ends the phase
                    await self._publish(events)
                    return
            await _send(conn, p.TestResults(
                error=report.error, time_limit_exceeded=report.time_limit_exceeded,
                output_list=report.outputs, passed_list=report.passed,
            ))

    # --- Internals

    def _limits(self) -> dict[str, int]:
        return {"min_players": self._settings.min_players, "max_players": self._settings.max_players}

    def _require_game(self) -> Game:
        if self.game is None:
            raise GameError("no-game", "Game not in progress")
        return self.game

    async def _apply(self, action: Callable[[Game], list[Event]]) -> None:
        async with self.lock:
            await self._publish(action(self._require_game()))
            self._stop_ticker_if_over()

    async def _tick_every_second(self) -> None:
        loop = asyncio.get_running_loop()
        next_tick = loop.time()
        while True:
            async with self.lock:
                game = self.game
                if game is None or game.is_over:
                    return
                await self._publish(game.tick())
                if game.is_over:
                    return
            next_tick += 1
            await asyncio.sleep(max(0.0, next_tick - loop.time()))

    def _stop_ticker_if_over(self) -> None:
        if self.game and self.game.is_over and self._ticker and not self._ticker.done():
            self._ticker.cancel()

    async def _publish(self, events: Iterable[Event]) -> None:
        for event in events:
            sends = []
            for player_id, conn in self.members.items():
                message = views.render(event, player_id)
                if message is not None:
                    sends.append(_send(conn, message))
            await asyncio.gather(*sends)

    async def _broadcast(self, message: p.Outbound) -> None:
        await asyncio.gather(*(_send(conn, message) for conn in self.members.values()))


async def _send(conn: Connection, message: p.Outbound) -> None:
    try:
        await conn.send(message.to_json())
    except Exception:  # a closed socket is cleaned up by its own connection handler
        log.debug("send failed", exc_info=True)


class RoomRegistry:
    CODE_ALPHABET = string.ascii_uppercase + string.digits
    CODE_LENGTH = 6

    def __init__(self, make_room: Callable[[str], Room]):
        self._make_room = make_room
        self.rooms: dict[str, Room] = {}

    def create(self) -> Room:
        while True:
            code = "".join(secrets.choice(self.CODE_ALPHABET) for _ in range(self.CODE_LENGTH))
            if code not in self.rooms:
                room = self._make_room(code)
                self.rooms[code] = room
                return room

    def get(self, room_id: str) -> Optional[Room]:
        return self.rooms.get(room_id.strip().upper())

    async def discard_if_empty(self, room: Room) -> None:
        if room.is_empty and self.rooms.get(room.id) is room:
            del self.rooms[room.id]
            await room.close()
            log.info("Deleted empty room: %s", room.id)
