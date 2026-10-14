"""Regression tests for the defects found in the architecture audit.

These were strict xfails in step 1; each one now passes. IDs refer to the audit.
"""
import pytest

from support.game import assert_never, make_lobby, start_coding, start_game, start_voting

# --- Security

async def test_s3_crewmates_are_not_told_who_the_imposter_is(server, connect):
    game = await start_game(connect, server, 3)
    for name in game.crewmates:
        assert "imposterId" not in game.started[name]


async def test_s3_imposter_does_not_receive_the_problem_statement(server, connect):
    game = await start_game(connect, server, 3)
    assert set(game.started[game.imposter]["problem"]) == {"topics", "code"}


async def test_s3_imposter_does_not_receive_the_test_cases(server, connect):
    game = await start_game(connect, server, 3)
    assert game.started[game.imposter]["testCycle"] == []


@pytest.mark.slow
async def test_s3_imposter_can_still_run_tests_on_their_turn(fast_server, connect):
    # 3 players, 3 one-second turns: every player, including the imposter, gets one.
    game = await start_coding(connect, fast_server, 3)
    imposter = game[game.imposter]
    if game.order[0] != game.imposter:
        while (await imposter.expect("next-turn", timeout=3))["currentPlayer"] != game.imposter:
            pass

    await game.send(game.imposter, "run-test-cycle")

    results = await imposter.expect("test-results", timeout=10)
    assert len(results["passedList"]) == len(game.test_cycle)


async def test_s2_forged_stdout_does_not_solve_the_problem(server, connect):
    game = await start_coding(connect, server, 3)
    current = game.order[0]
    forged = (
        "import json, os, sys\n"
        "print(json.dumps({'results': [{'output': None, 'error': None}] * 3}))\n"
        "print(json.dumps([{'output': None, 'passed': True}]))\n"
        "sys.stdout.flush()\n"
        "os._exit(0)\n"
    )
    await game.send(current, "new-code", code=forged)
    await game.send(current, "run-test-cycle")

    results = await game[current].expect("test-results", timeout=10)
    assert results["error"] is True
    await assert_never(game[current], "coding-over")


async def test_s4_chat_cannot_impersonate_another_player(server, connect):
    game = await start_coding(connect, server, 3)
    await game["bob"].send("send-message", roomId=game.room_id, playerId="alice",
                           message="I'm the imposter", timestamp="")
    chat = (await game["carol"].expect("chat-update"))["chat"]
    assert chat[-1]["sender"] == "bob"


@pytest.mark.parametrize("name", ["System", "system", " SYSTEM "])
async def test_s4_username_system_is_rejected(server, connect, name):
    room_id, _ = await make_lobby(connect, server, 1)
    fake = await connect(server, "fake")
    await fake.send("join-room", roomId=room_id, playerId=name)
    assert (await fake.expect("unable-to-join"))["errorMessage"].endswith("is reserved")


async def test_s5_only_host_can_start_game(server, connect):
    room_id, (host, bob, _carol) = await make_lobby(connect, server, 3)
    await bob.send("start-game", roomId=room_id)
    assert (await bob.expect("error"))["code"] == "not-host"
    await assert_never(host, "game-started")


async def test_s5_only_current_player_can_edit_code(server, connect):
    game = await start_coding(connect, server, 3)
    other = game.order[1]
    await game.send(other, "new-code", code="# overwrite")
    assert (await game[other].expect("error"))["code"] == "not-your-turn"
    await assert_never(game[game.order[0]], "new-code")


async def test_s5_turns_cannot_be_ended_by_clients(server, connect):
    game = await start_coding(connect, server, 3)
    other = game.order[1]
    await game.send(other, "next-turn", code="# hijack")
    assert (await game[other].expect("error"))["code"] == "unknown-type"
    await assert_never(game[game.order[0]], "next-turn")


async def test_s6_a_player_cannot_vote_more_than_once(server, connect):
    game = await start_voting(connect, server, 3)
    for _ in range(3):
        await game.send("alice", "cast-vote", votedId="bob")

    assert (await game["alice"].expect("error"))["code"] == "already-voted"
    await assert_never(game["alice"], "voting-over")


async def test_s7_oversized_code_is_rejected(server, connect):
    game = await start_coding(connect, server, 3)
    current = game.order[0]
    await game.send(current, "new-code", code="x" * 20_001)
    assert (await game[current].expect("error"))["code"] == "invalid-message"


# --- Correctness

async def test_disconnect_does_not_end_briefing_unless_everyone_left_is_ready(server, connect):
    game = await start_game(connect, server, 4)
    ready, leaver = game.crewmates[:2]

    await game.send(ready, "set-ready")
    await game[ready].expect("player-ready")
    await game[leaver].close()

    await assert_never(game[ready], "briefing-over")


async def test_disconnect_ends_briefing_when_everyone_left_is_ready(server, connect):
    game = await start_game(connect, server, 4)
    leaver = game.crewmates[0]
    for name in game.order:
        if name != leaver:
            await game.send(name, "set-ready")
    await game[leaver].close()

    for name in game.order:
        if name != leaver:
            await game[name].expect("briefing-over")


async def test_switching_rooms_does_not_leave_a_ghost(server, connect):
    ghost = await connect(server, "ghost")
    await ghost.send("create-room", playerId="ghost")
    first_room = (await ghost.expect("room-created"))["roomId"]
    await ghost.send("create-room", playerId="ghost")
    await ghost.expect("room-created")

    bob = await connect(server, "bob")
    await bob.send("join-room", roomId=first_room, playerId="bob")
    # The first room emptied when the ghost moved, so it no longer exists.
    assert (await bob.expect("unable-to-join"))["errorMessage"] == "Room does not exist"


async def test_errors_are_json(server, connect):
    c = await connect(server)
    await c.send_raw("{not json")
    await c.expect("error", timeout=1)


@pytest.mark.slow
async def test_coding_times_out_without_client_cooperation(fast_server, connect):
    game = await start_coding(connect, fast_server, 3)
    await game[game.order[0]].expect("coding-over", timeout=6)
