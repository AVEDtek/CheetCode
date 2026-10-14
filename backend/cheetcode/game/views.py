"""Turn game events into the message each player is allowed to see.

This is the only place game state becomes outbound messages, so it is the only
place secrets (who the imposter is, the problem statement, the test cases) can leak.
"""
from typing import Optional

from cheetcode import protocol as p
from cheetcode.game.events import (
    BriefingEnded,
    BriefingTick,
    Chat,
    ChatChanged,
    CodeEdited,
    CodingEnded,
    CodingTick,
    Event,
    GameAborted,
    GameBegan,
    PlayersChanged,
    ReadyCountChanged,
    TurnPassed,
    VotesChanged,
    VotingEnded,
    VotingTick,
)
from cheetcode.problems import Problem


def render(event: Event, recipient: str) -> Optional[p.Outbound]:
    """The message `recipient` should receive for `event`, or None."""
    if isinstance(event, GameBegan):
        is_imposter = recipient == event.imposter
        return p.GameStarted(
            player_list=list(event.players),
            imposter_id=recipient if is_imposter else None,
            chat=_chat(event.chat),
            problem=_imposter_brief(event.problem) if is_imposter else _problem_view(event.problem),
            # Inputs and expected outputs would give the problem away.
            test_cycle=[] if is_imposter else list(event.problem.tests),
            turn_seconds=event.turn_seconds,
            voting_seconds=event.voting_seconds,
        )
    if isinstance(event, BriefingTick):
        return p.BriefingTimeLeft(briefing_time_left=event.seconds_left)
    if isinstance(event, ReadyCountChanged):
        return p.PlayerReady(ready_count=event.count)
    if isinstance(event, BriefingEnded):
        return p.BriefingOver()
    if isinstance(event, CodingTick):
        return p.CodingTimeLeft(coding_time_left=event.coding_seconds_left,
                                turn_time_left=event.turn_seconds_left)
    if isinstance(event, CodeEdited):
        # The author already has this code in their editor; echoing it back
        # would fight with their cursor.
        return None if recipient == event.author else p.NewCodeBroadcast(code=event.code)
    if isinstance(event, TurnPassed):
        return p.NextTurn(current_player=event.current_player, code=event.code,
                          chat=_chat(event.chat))
    if isinstance(event, ChatChanged):
        return p.ChatUpdate(chat=_chat(event.chat))
    if isinstance(event, CodingEnded):
        return p.CodingOver(
            reason=event.reason,
            solved_by=event.solved_by,
            commits=[p.Commit(player_id=c.player_id, code=c.code) for c in event.commits],
            votes=dict(event.votes),
            chat=_chat(event.chat),
        )
    if isinstance(event, VotesChanged):
        return p.VoteCasted(vote_list=dict(event.votes), chat=_chat(event.chat))
    if isinstance(event, VotingTick):
        return p.VotingTimeLeft(voting_time_left=event.seconds_left)
    if isinstance(event, VotingEnded):
        return p.VotingOver(voted=list(event.voted),
                            voted_correctly=event.imposter in event.voted,
                            imposter_id=event.imposter)
    if isinstance(event, PlayersChanged):
        return p.GamePlayersUpdate(player_list=list(event.players),
                                   current_player=event.current_player,
                                   chat=_chat(event.chat))
    if isinstance(event, GameAborted):
        if event.reason == "imposter-disconnected":
            return p.ImposterDisconnected()
        return p.NotEnoughPlayers()
    raise TypeError(f"unhandled event: {event!r}")


def _chat(chat: Chat):
    return [p.ChatMessage(sender=m.sender, message=m.message, timestamp=m.timestamp)
            for m in chat]


def _problem_view(problem: Problem) -> p.ProblemView:
    return p.ProblemView(
        id=problem.id, title=problem.title, difficulty=problem.difficulty,
        description=problem.description, examples=problem.examples,
        constraints=problem.constraints, topics=problem.topics, code=problem.code,
    )


def _imposter_brief(problem: Problem) -> p.ImposterBrief:
    return p.ImposterBrief(topics=problem.topics, code=problem.code)
