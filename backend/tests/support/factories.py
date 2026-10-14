"""Builders for unit tests: a tiny problem and games in each phase."""
import random

from cheetcode.config import Settings
from cheetcode.game.state import Game
from cheetcode.problems import Problem

# Short phases so tests can tick through them: 2 turns of 2s each.
SETTINGS = Settings(briefing_seconds=3, coding_seconds=4, turn_seconds=2, voting_seconds=3)

ADD = Problem(
    id=1, title="Add", difficulty="Easy", description="Add two numbers.",
    examples=["Input: a = 1, b = 2\nOutput: 3"], constraints=[], topics=["Math"],
    code="def add(a, b):\n    pass",
    testCycle=[{"input": {"a": 1, "b": 2}, "expected": 3},
               {"input": {"a": -1, "b": 1}, "expected": 0}],
)


def new_game(n=4, imposter=None, seed=0):
    game = Game([f"p{i}" for i in range(n)], ADD, SETTINGS, random.Random(seed), clock=lambda: 0.0)
    if imposter is not None:
        game.imposter = imposter
    return game


def coding_game(n=4, imposter=None):
    game = new_game(n, imposter)
    for player in list(game.players):
        game.set_ready(player)
    return game


def voting_game(n=4, imposter=None):
    game = coding_game(n, imposter)
    game.submit_solution(game.current_player, "solved")
    return game


def names(events):
    return [type(e).__name__ for e in events]
