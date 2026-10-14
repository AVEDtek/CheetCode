"""Timer-driven phase changes.

Runs against `fast_server`: briefing 2s, turns 1s, coding 3s (3 turns), voting 2s.
"""
import pytest

from support.game import start_coding, start_game

pytestmark = pytest.mark.slow


async def test_briefing_counts_down_then_times_out_into_coding(fast_server, connect):
    game = await start_game(connect, fast_server, 3)
    alice = game["alice"]

    assert [(await alice.expect("briefing-time-left"))["briefingTimeLeft"] for _ in range(2)] == [2, 1]
    await alice.expect("briefing-over", timeout=3)
    assert (await alice.expect("coding-time-left"))["codingTimeLeft"] == 3


async def test_turn_passes_with_the_shared_code_when_time_runs_out(fast_server, connect):
    game = await start_coding(connect, fast_server, 3)
    first, second, _ = game.order

    await game.send(first, "new-code", code="# mine")

    for c in game.clients.values():
        msg = await c.expect("next-turn", timeout=3)
        assert msg["currentPlayer"] == second
        assert msg["code"] == "# mine"
        assert msg["chat"][-1]["message"] == f"{second}'s turn to code."


async def test_coding_and_voting_time_out_without_any_client_action(fast_server, connect):
    game = await start_coding(connect, fast_server, 3)
    watcher = game[game.order[0]]

    over = await watcher.expect("coding-over", timeout=6)
    assert over["reason"] == "timeout" and "solvedBy" not in over
    assert [c["player_id"] for c in over["commits"]] == ["System", *game.order]

    result = await watcher.expect("voting-over", timeout=5)
    assert result == {"type": "voting-over", "voted": [], "votedCorrectly": False,
                      "imposterId": game.imposter}
