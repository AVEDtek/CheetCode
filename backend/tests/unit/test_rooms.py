"""Room coordination with fake connections and a stub test runner."""
import asyncio
import json
import random
import threading

import pytest

from cheetcode.game.state import GameError, Phase
from cheetcode.problems import ProblemBank
from cheetcode.rooms import JoinRejected, Room, RoomRegistry
from cheetcode.runner.runner import RUNNER_UNAVAILABLE, RemoteRunner, TestReport
from support.factories import ADD, SETTINGS

PASS = TestReport(False, False, [3, 0], [True, True])
FAIL = TestReport(False, False, [0, 0], [False, False])


class FakeConnection:
    def __init__(self):
        self.messages = []

    async def send(self, raw):
        self.messages.append(json.loads(raw))

    def types(self):
        return [m["type"] for m in self.messages]


class StubRunner:
    """Returns a fixed report; can be held open to simulate a slow run."""

    def __init__(self, report):
        self.report = report
        self.release = threading.Event()
        self.release.set()
        self.started = threading.Event()
        self.warm_ups = 0

    def warm_up(self):
        self.warm_ups += 1

    def __call__(self, code, problem, timeout):
        self.started.set()
        self.release.wait(5)
        return self.report


_rooms = []


def make_room(runner=None, code="ROOM01"):
    room = Room(code, SETTINGS, ProblemBank([ADD]), runner or StubRunner(FAIL),
                random.Random(0), clock=lambda: 0.0)
    _rooms.append(room)
    return room


async def coding_room(runner=None, n=3):
    room = make_room(runner)
    conns = {f"p{i}": FakeConnection() for i in range(n)}
    for name, conn in conns.items():
        await room.join(name, conn)
    await room.start_game("p0")
    for name in conns:
        await room.set_ready(name)
    return room, conns


@pytest.fixture(autouse=True)
async def close_rooms():
    yield
    for room in _rooms:
        await room.close()
    _rooms.clear()


async def test_join_rules():
    room = make_room()
    await room.join("p0", FakeConnection(), creating=True)
    with pytest.raises(JoinRejected, match="Username already taken"):
        await room.join("p0", FakeConnection())
    for i in range(1, SETTINGS.max_players):
        await room.join(f"p{i}", FakeConnection())
    with pytest.raises(JoinRejected, match="Room is full"):
        await room.join("extra", FakeConnection())


async def test_first_member_is_host_and_host_passes_on_leave():
    room = make_room()
    for name in ("p0", "p1", "p2"):
        await room.join(name, FakeConnection())
    assert room.host == "p0"
    await room.leave("p0")
    assert room.host == "p1"


async def test_only_host_starts():
    room = make_room()
    for name in ("p0", "p1", "p2"):
        await room.join(name, FakeConnection())
    with pytest.raises(GameError) as e:
        await room.start_game("p1")
    assert e.value.code == "not-host"


async def test_passing_run_ends_coding_for_everyone():
    room, conns = await coding_room(StubRunner(PASS))
    current = room.game.current_player

    await room.run_tests(current, conns[current])

    assert room.game.phase is Phase.VOTING
    for conn in conns.values():
        assert "coding-over" in conn.types()
    assert "test-results" not in conns[current].types()


async def test_failing_run_reports_to_the_runner_only():
    room, conns = await coding_room(StubRunner(FAIL))
    current = room.game.current_player

    await room.run_tests(current, conns[current])

    assert conns[current].messages[-1]["type"] == "test-results"
    assert all("test-results" not in c.types() for name, c in conns.items() if name != current)


async def test_one_run_at_a_time_per_room():
    runner = StubRunner(FAIL)
    runner.release.clear()
    room, conns = await coding_room(runner)
    current = room.game.current_player

    first = asyncio.create_task(room.run_tests(current, conns[current]))
    await asyncio.to_thread(runner.started.wait, 5)
    with pytest.raises(GameError) as e:
        await room.run_tests(current, conns[current])
    assert e.value.code == "tests-running"

    runner.release.set()
    await first


async def test_room_stays_responsive_while_tests_run():
    runner = StubRunner(FAIL)
    runner.release.clear()
    room, conns = await coding_room(runner)
    current = room.game.current_player

    run = asyncio.create_task(room.run_tests(current, conns[current]))
    await asyncio.to_thread(runner.started.wait, 5)
    await room.send_chat("p1", "still here", "")
    assert conns["p2"].messages[-1]["type"] == "chat-update"

    runner.release.set()
    await run


async def test_passing_run_that_finishes_after_coding_ended_just_reports():
    runner = StubRunner(PASS)
    runner.release.clear()
    room, conns = await coding_room(runner)
    current = room.game.current_player

    run = asyncio.create_task(room.run_tests(current, conns[current]))
    await asyncio.to_thread(runner.started.wait, 5)
    async with room.lock:
        room.game.submit_solution(current, "someone else's win")
    runner.release.set()
    await run

    assert conns[current].messages[-1]["type"] == "test-results"
    assert room.game.commits[-1].code == "someone else's win"  # the late run added nothing


async def test_runner_is_woken_when_a_room_is_created_and_when_its_game_starts():
    runner = StubRunner(FAIL)
    room = make_room(runner)
    await room.join("p0", FakeConnection(), creating=True)
    await room.join("p1", FakeConnection())
    await room.join("p2", FakeConnection())
    assert runner.warm_ups == 1

    await room.start_game("p0")
    assert runner.warm_ups == 2


async def test_unreachable_runner_fails_the_run_but_not_the_game(unused_url):
    room, conns = await coding_room(RemoteRunner(unused_url, "token", request_timeout=2))
    current = room.game.current_player

    await room.run_tests(current, conns[current])

    result = conns[current].messages[-1]
    assert result["type"] == "test-results" and result["error"]
    assert result["outputList"] == [RUNNER_UNAVAILABLE] * 2
    assert room.game.phase is Phase.CODING
    await room.run_tests(current, conns[current])  # not stuck "already running"


async def test_ticker_stops_when_the_game_ends():
    room, _conns = await coding_room()
    await room.leave(room.game.imposter)

    assert room.game.phase is Phase.ABORTED
    await asyncio.sleep(0)
    assert room._ticker.done()


async def test_registry_discards_empty_rooms_and_closes_them():
    registry = RoomRegistry(lambda code: make_room(code=code))
    room = registry.create()
    assert registry.get(room.id.lower()) is room

    await registry.discard_if_empty(room)

    assert registry.get(room.id) is None and room.closed
    with pytest.raises(JoinRejected, match="Room does not exist"):
        await room.join("late", FakeConnection())
