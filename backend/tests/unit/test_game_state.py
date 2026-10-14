import random

import pytest

from cheetcode.game.events import (
    BriefingEnded,
    BriefingTick,
    CodeEdited,
    CodingEnded,
    CodingTick,
    CommitEntry,
    GameAborted,
    GameBegan,
    PlayersChanged,
    ReadyCountChanged,
    VotesChanged,
    VotingEnded,
    VotingTick,
)
from cheetcode.game.state import Game, GameError, Phase
from support.factories import ADD, SETTINGS, coding_game, names, new_game, voting_game


def tick_until(game, event_type, limit=20):
    for _ in range(limit):
        events = game.tick()
        if any(isinstance(e, event_type) for e in events):
            return events
    raise AssertionError(f"no {event_type.__name__} within {limit} ticks")


# --- Setup

def test_new_game():
    game = new_game(4)
    assert game.phase is Phase.BRIEFING
    assert sorted(game.players) == ["p0", "p1", "p2", "p3"]
    assert game.imposter in game.players
    assert game.code == ADD.code
    assert game.commits == [CommitEntry("System", ADD.code)]
    assert [(m.sender, m.message) for m in game.chat] == [
        ("System", "Chatroom is open. Keep your clues subtle.")]


def test_seeded_rng_makes_setup_reproducible():
    a, b = new_game(5, seed=7), new_game(5, seed=7)
    assert (a.players, a.imposter) == (b.players, b.imposter)


def test_needs_minimum_players():
    with pytest.raises(GameError) as e:
        Game(["p0", "p1"], ADD, SETTINGS, random.Random(0), clock=lambda: 0.0)
    assert e.value.code == "not-enough-players"


def test_begin_announces_players_and_imposter():
    game = new_game(3)
    (began,) = game.begin()
    assert isinstance(began, GameBegan)
    assert began.players == tuple(game.players) and began.imposter == game.imposter


# --- Briefing

def test_briefing_counts_down_then_starts_coding():
    game = new_game()
    assert [game.tick() for _ in range(3)] == [[BriefingTick(3)], [BriefingTick(2)], [BriefingTick(1)]]
    assert game.tick() == [BriefingEnded(), CodingTick(4, 2)]
    assert game.phase is Phase.CODING


def test_everyone_ready_ends_briefing_early():
    game = new_game(3)
    p0, p1, p2 = game.players
    assert game.set_ready(p0) == [ReadyCountChanged(1)]
    assert game.set_ready(p0) == [ReadyCountChanged(1)]
    assert game.set_ready(p1) == [ReadyCountChanged(2)]
    assert game.set_ready(p2) == [ReadyCountChanged(3), BriefingEnded(), CodingTick(4, 2)]


def test_set_ready_outside_briefing_is_rejected():
    game = coding_game()
    with pytest.raises(GameError) as e:
        game.set_ready(game.players[0])
    assert e.value.code == "wrong-phase"


def test_actions_by_non_players_are_rejected():
    with pytest.raises(GameError) as e:
        new_game().set_ready("stranger")
    assert e.value.code == "not-in-game"


# --- Coding

def test_turn_passes_when_turn_time_runs_out():
    game = coding_game()
    first, second = game.players[0], game.players[1]
    game.edit_code(first, "# first")

    assert game.tick() == [CodingTick(3, 1)]
    events = game.tick()

    assert names(events) == ["TurnPassed", "CodingTick"]
    assert events[0].current_player == second and events[0].code == "# first"
    assert events[0].chat[-1].message == f"{second}'s turn to code."
    assert events[1] == CodingTick(2, 2)
    assert game.commits[-1] == CommitEntry(first, "# first")


def test_coding_times_out_into_voting():
    game = coding_game()
    events = tick_until(game, CodingEnded)

    ended = events[0]
    assert ended.reason == "timeout" and ended.solved_by is None
    assert [c.player_id for c in ended.commits] == ["System", *game.players[:2]]
    assert ended.chat[-1].message == "Voting has begun. Vote for the imposter!"
    assert events[1] == VotingTick(3)
    assert game.phase is Phase.VOTING


def test_only_current_player_edits_code():
    game = coding_game()
    current, other = game.players[0], game.players[1]

    assert game.edit_code(current, "x = 1") == [CodeEdited("x = 1", current)]
    assert game.edit_code(current, "x = 1") == []  # unchanged
    with pytest.raises(GameError) as e:
        game.edit_code(other, "x = 2")
    assert e.value.code == "not-your-turn"
    assert game.code == "x = 1"


def test_edit_code_outside_coding_is_rejected():
    game = new_game()
    with pytest.raises(GameError) as e:
        game.edit_code(game.players[0], "x")
    assert e.value.code == "wrong-phase"


def test_code_for_test_run_is_the_shared_code_for_the_current_player_only():
    game = coding_game()
    game.edit_code(game.players[0], "x = 1")
    assert game.code_for_test_run(game.players[0]) == "x = 1"
    with pytest.raises(GameError):
        game.code_for_test_run(game.players[1])


def test_solution_ends_coding():
    game = coding_game()
    solver = game.players[0]

    events = game.submit_solution(solver, "solution")

    assert names(events) == ["CodingEnded", "VotingTick"]
    assert events[0].reason == "solved" and events[0].solved_by == solver
    assert game.commits[-1] == CommitEntry(solver, "solution")
    assert game.submit_solution(solver, "again") == []  # coding already over


def test_chat_is_allowed_in_any_phase():
    game = voting_game()
    (changed,) = game.send_chat(game.players[0], "hi", "10:42 AM")
    assert (changed.chat[-1].sender, changed.chat[-1].message) == (game.players[0], "hi")


# --- Voting

def test_vote_updates_tally_and_announces():
    game = voting_game(3)
    p0, p1, _ = game.players
    (changed,) = game.cast_vote(p0, p1)
    assert isinstance(changed, VotesChanged)
    assert changed.votes == {p: (1 if p == p1 else 0) for p in game.players}
    assert changed.chat[-1].message == f"{p0} has cast their vote."


@pytest.mark.parametrize("voter, target, code", [
    (0, 0, "invalid-vote"),
    (0, "nobody", "unknown-player"),
])
def test_invalid_votes(voter, target, code):
    game = voting_game(3)
    target = game.players[target] if isinstance(target, int) else target
    with pytest.raises(GameError) as e:
        game.cast_vote(game.players[voter], target)
    assert e.value.code == code


def test_each_player_votes_once():
    game = voting_game(3)
    p0, p1, _ = game.players
    game.cast_vote(p0, p1)
    with pytest.raises(GameError) as e:
        game.cast_vote(p0, p1)
    assert e.value.code == "already-voted"
    assert game.tally()[p1] == 1


def test_vote_outside_voting_is_rejected():
    game = coding_game()
    with pytest.raises(GameError) as e:
        game.cast_vote(game.players[0], game.players[1])
    assert e.value.code == "wrong-phase"


def test_voting_ends_when_everyone_has_voted():
    game = voting_game(3, imposter="p1")
    game.cast_vote("p0", "p1")
    game.cast_vote("p1", "p2")
    events = game.cast_vote("p2", "p1")
    assert events[-1] == VotingEnded(("p1",), "p1")
    assert game.phase is Phase.RESULTS


def test_tie_lists_every_top_candidate_in_turn_order():
    game = voting_game(3)
    p0, p1, p2 = game.players
    game.votes = {p0: p1, p1: p2, p2: p0}
    assert game.voted_out() == [p0, p1, p2]


def test_no_votes_means_no_one_voted_out():
    game = voting_game(3)
    events = tick_until(game, VotingEnded)
    assert events == [VotingEnded((), game.imposter)]


# --- Players leaving

def test_leaving_before_current_player_keeps_the_turn():
    game = coding_game(4, imposter="nobody")
    game.current_index = 2
    current = game.current_player

    game.remove_player(game.players[0])

    assert game.current_player == current


def test_leaving_after_current_player_keeps_the_turn():
    game = coding_game(4, imposter="nobody")
    current = game.current_player
    game.remove_player(game.players[3])
    assert game.current_player == current


def test_current_player_leaving_passes_the_turn():
    game = coding_game(4, imposter="nobody")
    leaver, successor = game.players[1], game.players[2]
    game.current_index = 1

    (changed,) = game.remove_player(leaver)

    assert isinstance(changed, PlayersChanged)
    assert changed.current_player == successor
    assert [m.message for m in changed.chat[-2:]] == [
        f"{leaver} disconnected.", f"{successor}'s turn to code."]


def test_last_player_in_order_leaving_on_their_turn_wraps_to_first():
    game = coding_game(4, imposter="nobody")
    game.current_index = 3
    game.remove_player(game.players[3])
    assert game.current_index == 0


@pytest.mark.parametrize("current_index", [0, 1, 2, 3])
def test_current_index_stays_valid_when_imposter_leaves(current_index):
    # Audit: the old server raised IndexError here.
    game = coding_game(4)
    game.current_index = current_index
    assert game.remove_player(game.imposter) == [GameAborted("imposter-disconnected")]
    assert game.phase is Phase.ABORTED
    assert 0 <= game.current_index < len(game.players)


def test_dropping_below_minimum_aborts():
    game = coding_game(3, imposter="nobody")
    assert game.remove_player(game.players[0]) == [GameAborted("not-enough-players")]
    assert game.is_over
    assert game.tick() == []


def test_briefing_ends_if_everyone_remaining_is_ready():
    game = new_game(4, imposter="nobody")
    p0, p1, p2, p3 = game.players
    for p in (p0, p1, p2):
        game.set_ready(p)

    events = game.remove_player(p3)

    assert names(events) == ["PlayersChanged", "BriefingEnded", "CodingTick"]


def test_briefing_continues_if_someone_remaining_is_not_ready():
    # Audit: the old server ended briefing once ready >= players // 3.
    game = new_game(4, imposter="nobody")
    game.set_ready(game.players[0])
    events = game.remove_player(game.players[1])
    assert names(events) == ["PlayersChanged"]
    assert game.phase is Phase.BRIEFING


def test_voting_ends_if_everyone_remaining_has_voted():
    game = voting_game(4, imposter="nobody")
    p0, p1, p2, p3 = game.players
    game.cast_vote(p0, p1)
    game.cast_vote(p1, p2)
    game.cast_vote(p2, p1)

    events = game.remove_player(p3)

    assert names(events) == ["PlayersChanged", "VotingEnded"]
    assert events[-1].voted == (p1,)


def test_votes_for_a_departed_player_stop_counting():
    game = voting_game(4, imposter="nobody")
    p0, p1, _, _ = game.players
    game.cast_vote(p0, p1)
    game.remove_player(p1)
    assert p1 not in game.tally() and game.voted_out() == []


def test_leaving_after_the_game_is_over_changes_nothing_visible():
    game = voting_game(3)
    tick_until(game, VotingEnded)
    assert game.remove_player(game.imposter) == []
    assert game.phase is Phase.RESULTS


def test_unknown_player_leaving_is_ignored():
    assert new_game().remove_player("stranger") == []

