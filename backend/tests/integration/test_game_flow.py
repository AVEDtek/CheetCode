"""One game from start to results, driven by player actions.

Uses the production phase durations; every phase here ends early because of what
the players do (all ready, a solve, all votes in), so no test waits on a timer.
"""
import pytest

from support.game import (
    assert_never,
    finish_briefing,
    solution_for,
    start_coding,
    start_game,
    start_voting,
)

PROBLEM_KEYS = {"id", "title", "difficulty", "description", "examples", "constraints", "topics", "code"}


# --- Game start and briefing

async def test_crewmates_get_the_problem_but_not_the_imposter(server, connect):
    game = await start_game(connect, server, 3)

    assert sorted(game.order) == ["alice", "bob", "carol"]
    assert game.imposter in game.order
    for name in game.crewmates:
        msg = game.started[name]
        assert "imposterId" not in msg
        assert set(msg["problem"]) == PROBLEM_KEYS
        assert msg["testCycle"] and all({"input", "expected"} <= set(t) for t in msg["testCycle"])
        assert [m["sender"] for m in msg["chat"]] == ["System"]
        assert (msg["turnSeconds"], msg["votingSeconds"]) == (30, 120)


async def test_imposter_learns_their_role_and_only_topics_and_starter_code(server, connect):
    game = await start_game(connect, server, 3)
    msg = game.started[game.imposter]

    assert msg["imposterId"] == game.imposter
    assert msg["problem"] == {"topics": game.problem["topics"], "code": game.problem["code"]}
    assert msg["playerList"] == game.order
    assert msg["testCycle"] == []


async def test_briefing_counts_down(server, connect):
    game = await start_game(connect, server, 3)
    tick = await game["alice"].expect("briefing-time-left")
    assert 0 < tick["briefingTimeLeft"] <= 30


async def test_ready_count_is_broadcast(server, connect):
    game = await start_game(connect, server, 3)
    await game.send("bob", "set-ready")
    for c in game.clients.values():
        assert (await c.expect("player-ready"))["readyCount"] == 1


async def test_ready_twice_counts_once(server, connect):
    game = await start_game(connect, server, 3)
    await game.send("bob", "set-ready")
    await game.send("bob", "set-ready")
    counts = [m["readyCount"] for m in await game["alice"].collect(0.3) if m["type"] == "player-ready"]
    assert counts == [1, 1]


async def test_briefing_ends_when_everyone_is_ready(server, connect):
    game = await start_game(connect, server, 3)
    await finish_briefing(game)

    tick = await game["alice"].expect("coding-time-left")
    assert tick == {"type": "coding-time-left", "codingTimeLeft": 300, "turnTimeLeft": 30}


async def test_set_ready_outside_briefing_is_rejected(server, connect):
    game = await start_coding(connect, server, 3)
    await game.send("alice", "set-ready")
    assert await game["alice"].expect("error") == {
        "type": "error", "code": "wrong-phase", "message": "Not in briefing phase"}


# --- Coding phase

async def test_current_players_code_goes_to_everyone_else(server, connect):
    game = await start_coding(connect, server, 3)
    current, *others = game.order

    await game.send(current, "new-code", code="x = 1")

    for name in others:
        assert (await game[name].expect("new-code"))["code"] == "x = 1"
    await assert_never(game[current], "new-code", seconds=0.2)


async def test_other_players_cannot_edit_code(server, connect):
    game = await start_coding(connect, server, 3)
    current, other, _ = game.order

    await game.send(other, "new-code", code="# overwrite")

    assert (await game[other].expect("error"))["code"] == "not-your-turn"
    await assert_never(game[current], "new-code")


async def test_chat_message_is_appended_and_broadcast(server, connect):
    game = await start_coding(connect, server, 3)
    await game.send("bob", "send-message", message="hi", timestamp="10:42 AM")
    for c in game.clients.values():
        chat = (await c.expect("chat-update"))["chat"]
        assert chat[-1] == {"sender": "bob", "message": "hi", "timestamp": "10:42 AM"}


async def test_empty_or_oversized_chat_is_rejected(server, connect):
    game = await start_coding(connect, server, 3)
    await game.send("bob", "send-message", message="", timestamp="")
    assert (await game["bob"].expect("error"))["code"] == "invalid-message"
    await game.send("bob", "send-message", message="x" * 501, timestamp="")
    assert (await game["bob"].expect("error"))["code"] == "invalid-message"


async def test_failing_solution_reports_results_to_sender_only(server, connect):
    game = await start_coding(connect, server, 3)
    current, other, _ = game.order
    n = len(game.test_cycle)

    await game.send(current, "run-test-cycle")  # the starter code just `pass`es

    results = await game[current].expect("test-results", timeout=10)
    assert results == {"type": "test-results", "error": False, "timeLimitExceeded": False,
                       "outputList": [None] * n, "passedList": [False] * n}
    await assert_never(game[other], "test-results", seconds=0.3)


async def test_tests_run_against_the_shared_code_not_the_message(server, connect):
    game = await start_coding(connect, server, 3)
    current = game.order[0]
    code = solution_for(game.problem, game.test_cycle)

    # The frontend sends its editor contents along; the server ignores them.
    await game.send(current, "run-test-cycle", code=code)

    results = await game[current].expect("test-results", timeout=10)
    assert not any(results["passedList"])


async def test_syntax_error_reports_traceback_for_every_case(server, connect):
    game = await start_coding(connect, server, 3)
    current = game.order[0]
    n = len(game.test_cycle)

    await game.send(current, "new-code", code="def f(:\n")
    await game.send(current, "run-test-cycle")

    results = await game[current].expect("test-results", timeout=10)
    assert results["error"] is True and results["timeLimitExceeded"] is False
    assert results["passedList"] == [False] * n
    assert len(results["outputList"]) == n and "SyntaxError" in results["outputList"][0]


@pytest.mark.slow
async def test_infinite_loop_hits_time_limit(server, connect):
    game = await start_coding(connect, server, 3)
    current = game.order[0]
    n = len(game.test_cycle)

    await game.send(current, "new-code", code="while True:\n    pass\n")
    await game.send(current, "run-test-cycle")

    results = await game[current].expect("test-results", timeout=15)
    assert results == {"type": "test-results", "error": True, "timeLimitExceeded": True,
                       "outputList": ["Time Limit Exceeded"] * n, "passedList": [False] * n}


async def test_only_current_player_can_run_tests(server, connect):
    game = await start_coding(connect, server, 3)
    await game.send(game.order[1], "run-test-cycle")
    assert (await game[game.order[1]].expect("error"))["code"] == "not-your-turn"


async def test_run_tests_outside_coding_is_rejected(server, connect):
    game = await start_game(connect, server, 3)
    await game.send(game.order[0], "run-test-cycle")
    assert (await game[game.order[0]].expect("error"))["message"] == "Coding not in progress"


async def test_passing_solution_ends_coding_for_everyone(server, connect):
    game = await start_coding(connect, server, 3)
    current = game.order[0]
    code = solution_for(game.problem, game.test_cycle)

    await game.send(current, "new-code", code=code)
    await game.send(current, "run-test-cycle")

    for c in game.clients.values():
        over = await c.expect("coding-over", timeout=10)
        assert over["reason"] == "solved" and over["solvedBy"] == current
        assert over["commits"][0] == {"player_id": "System", "code": game.problem["code"]}
        assert over["commits"][-1] == {"player_id": current, "code": code}
        assert over["votes"] == {"alice": 0, "bob": 0, "carol": 0}
        assert over["chat"][-1]["message"] == "Voting has begun. Vote for the imposter!"
        assert (await c.expect("voting-time-left"))["votingTimeLeft"] == 120


# --- Voting and results

async def test_vote_is_broadcast_with_tally_and_chat(server, connect):
    game = await start_voting(connect, server, 3)

    await game.send("alice", "cast-vote", votedId="bob")

    for c in game.clients.values():
        msg = await c.expect("vote-casted")
        assert msg["voteList"] == {"alice": 0, "bob": 1, "carol": 0}
        assert msg["chat"][-1]["message"] == "alice has cast their vote."


async def test_voting_ends_when_everyone_has_voted(server, connect):
    game = await start_voting(connect, server, 3)

    for name in game.order:
        target = game.imposter if name != game.imposter else game.crewmates[0]
        await game.send(name, "cast-vote", votedId=target)

    for c in game.clients.values():
        assert await c.expect("voting-over") == {
            "type": "voting-over", "voted": [game.imposter], "votedCorrectly": True,
            "imposterId": game.imposter,
        }


async def test_tied_vote_lists_every_top_candidate(server, connect):
    game = await start_voting(connect, server, 3)

    for voter, target in [("alice", "bob"), ("bob", "carol"), ("carol", "alice")]:
        await game.send(voter, "cast-vote", votedId=target)

    over = await game["alice"].expect("voting-over")
    assert sorted(over["voted"]) == ["alice", "bob", "carol"]
    assert over["votedCorrectly"] is True  # the imposter is among the tied players


@pytest.mark.parametrize("target, code", [
    ("alice", "invalid-vote"),   # voting for yourself
    ("nobody", "unknown-player"),
])
async def test_invalid_votes_are_rejected(server, connect, target, code):
    game = await start_voting(connect, server, 3)
    await game.send("alice", "cast-vote", votedId=target)
    assert (await game["alice"].expect("error"))["code"] == code


async def test_cast_vote_outside_voting_is_rejected(server, connect):
    game = await start_coding(connect, server, 3)
    await game.send("alice", "cast-vote", votedId="bob")
    assert (await game["alice"].expect("error"))["message"] == "Voting not in progress"


# --- Disconnects during a game

async def test_imposter_disconnect_aborts_game(server, connect):
    game = await start_coding(connect, server, 4)
    await game[game.imposter].close()

    for name in game.crewmates:
        await game[name].expect("imposter-disconnected")


async def test_crewmate_disconnect_below_three_players_aborts_game(server, connect):
    game = await start_coding(connect, server, 3)
    leaver = game.crewmates[0]
    await game[leaver].close()

    for name in game.order:
        if name != leaver:
            await game[name].expect("not-enough-players")


async def test_crewmate_disconnect_with_enough_players_continues(server, connect):
    game = await start_coding(connect, server, 4)
    leaver = next(p for p in game.crewmates if p != game.order[0])
    await game[leaver].close()

    remaining = [p for p in game.order if p != leaver]
    for name in remaining:
        update = await game[name].expect("game-players-update")
        assert update["playerList"] == remaining
        assert update["currentPlayer"] == game.order[0]
        assert update["chat"][-1]["message"] == f"{leaver} disconnected."

