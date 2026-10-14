"""Helpers that drive a room through the protocol the way the frontend does."""
import json
import re
from dataclasses import dataclass

from support.client import Client

NAMES = ["alice", "bob", "carol", "dave", "erin", "frank"]


async def make_lobby(connect, url, n):
    """Host creates a room and n-1 others join. Returns (room_id, [clients])."""
    host = await connect(url, NAMES[0])
    await host.send("create-room", playerId=NAMES[0])
    room_id = (await host.expect("room-created"))["roomId"]

    clients = [host]
    for name in NAMES[1:n]:
        client = await connect(url, name)
        await client.send("join-room", roomId=room_id, playerId=name)
        await client.expect("room-joined")
        clients.append(client)
    return room_id, clients


@dataclass
class StartedGame:
    room_id: str
    clients: dict[str, Client]
    started: dict[str, dict]  # each player's own game-started message

    @property
    def order(self) -> list[str]:
        """Players in turn order; the first is the current player when coding starts."""
        return next(iter(self.started.values()))["playerList"]

    @property
    def imposter(self) -> str:
        return next(name for name, msg in self.started.items() if "imposterId" in msg)

    @property
    def crewmates(self) -> list[str]:
        return [p for p in self.order if p != self.imposter]

    @property
    def problem(self) -> dict:
        return self.started[self.crewmates[0]]["problem"]

    @property
    def test_cycle(self) -> list:
        return self.started[self.crewmates[0]]["testCycle"]

    def __getitem__(self, name) -> Client:
        return self.clients[name]

    async def send(self, name, type_, **fields):
        await self.clients[name].send(type_, roomId=self.room_id, playerId=name, **fields)


async def start_game(connect, url, n) -> StartedGame:
    room_id, clients = await make_lobby(connect, url, n)
    await clients[0].send("start-game", roomId=room_id)
    started = {c.name: await c.expect("game-started") for c in clients}
    return StartedGame(room_id, {c.name: c for c in clients}, started)


async def finish_briefing(game: StartedGame):
    for name in game.order:
        await game.send(name, "set-ready")
    for client in game.clients.values():
        await client.expect("briefing-over")


async def start_coding(connect, url, n) -> StartedGame:
    game = await start_game(connect, url, n)
    await finish_briefing(game)
    return game


async def start_voting(connect, url, n) -> StartedGame:
    """Coding ends because the current player submits a passing solution."""
    game = await start_coding(connect, url, n)
    await game.send(game.order[0], "new-code", code=solution_for(game.problem, game.test_cycle))
    await game.send(game.order[0], "run-test-cycle")
    for client in game.clients.values():
        await client.expect("coding-over", timeout=10)
    return game


def function_name(problem):
    return re.match(r"def (\w+)", problem["code"]).group(1)


def solution_for(problem, test_cycle):
    """Code that passes every test case for any problem, via a lookup table."""
    table = {json.dumps(t["input"], sort_keys=True): t["expected"] for t in test_cycle}
    return (
        "import json\n"
        f"TABLE = json.loads({json.dumps(table)!r})\n"
        f"def {function_name(problem)}(**kwargs):\n"
        "    return TABLE[json.dumps(kwargs, sort_keys=True)]\n"
    )


async def assert_never(client, type_, seconds=0.5):
    received = [m["type"] for m in await client.collect(seconds)]
    assert type_ not in received, f"{client.name} unexpectedly received {type_!r}"
