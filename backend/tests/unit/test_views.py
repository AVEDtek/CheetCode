import json

from cheetcode.game import views
from cheetcode.game.events import CodeEdited, CodingEnded, GameAborted, VotingEnded
from cheetcode.game.state import Phase
from support.factories import ADD, coding_game, new_game


def render_json(event, recipient):
    message = views.render(event, recipient)
    return None if message is None else json.loads(message.to_json())


def test_crewmate_gets_full_problem_and_no_imposter():
    game = new_game(3, imposter="p0")
    (began,) = game.begin()

    msg = render_json(began, "p1")

    assert "imposterId" not in msg
    assert msg["problem"]["title"] == ADD.title and msg["problem"]["description"]
    assert msg["testCycle"] == [{"input": t.input, "expected": t.expected} for t in ADD.tests]
    assert msg["playerList"] == game.players


def test_imposter_gets_role_topics_and_starter_code_only():
    game = new_game(3, imposter="p0")
    (began,) = game.begin()

    msg = render_json(began, "p0")

    assert msg["imposterId"] == "p0"
    assert msg["problem"] == {"topics": ADD.topics, "code": ADD.code}
    assert msg["testCycle"] == []


def test_code_edit_is_not_echoed_to_its_author():
    event = CodeEdited("x = 1", author="p0")
    assert views.render(event, "p0") is None
    assert render_json(event, "p1") == {"type": "new-code", "code": "x = 1"}


def test_voting_over_reveals_the_imposter():
    assert render_json(VotingEnded(("p1",), "p1"), "p0") == {
        "type": "voting-over", "voted": ["p1"], "votedCorrectly": True, "imposterId": "p1"}
    assert render_json(VotingEnded((), "p1"), "p0")["votedCorrectly"] is False


def test_coding_over_on_timeout_omits_solved_by_and_keeps_commit_keys():
    game = coding_game(3)
    event = CodingEnded("timeout", None, tuple(game.commits), game.tally(), tuple(game.chat))
    msg = render_json(event, "p0")
    assert "solvedBy" not in msg
    assert msg["commits"] == [{"player_id": "System", "code": ADD.code}]


def test_abort_reasons_map_to_their_message_types():
    assert render_json(GameAborted("imposter-disconnected"), "p0") == {"type": "imposter-disconnected"}
    assert render_json(GameAborted("not-enough-players"), "p0") == {"type": "not-enough-players"}


def test_no_crewmate_message_names_the_imposter_before_voting_ends():
    """Play a whole game and inspect every message sent to every crewmate."""
    game = new_game(4, seed=3)
    crewmates = [p for p in game.players if p != game.imposter]

    events = list(game.begin())
    for player in list(game.players):
        events += game.set_ready(player)
    for _ in range(50):
        events += game.tick()
        if game.phase is Phase.VOTING:
            break
    for player in game.players:
        events += game.cast_vote(player, crewmates[0] if player != crewmates[0] else crewmates[1])

    leaked = []
    for event in events:
        for crewmate in crewmates:
            message = views.render(event, crewmate)
            if message is not None and message.type != "voting-over" and "imposterId" in message.to_json():
                leaked.append((crewmate, message.type))
    assert game.phase is Phase.RESULTS
    assert leaked == []
