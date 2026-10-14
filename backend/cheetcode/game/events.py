"""What happened in a game. Game methods return these; views turn them into messages.

Events carry snapshots (tuples, copied dicts), so rendering them later can never
observe a state the event didn't describe.
"""
from dataclasses import dataclass
from typing import Literal, Optional, Union

from cheetcode.problems import Problem


@dataclass(frozen=True)
class ChatEntry:
    sender: str
    message: str
    timestamp: Union[str, float]


@dataclass(frozen=True)
class CommitEntry:
    player_id: str
    code: str


Chat = tuple[ChatEntry, ...]


@dataclass(frozen=True)
class GameBegan:
    players: tuple[str, ...]  # in turn order
    imposter: str
    problem: Problem
    chat: Chat
    turn_seconds: int
    voting_seconds: int


@dataclass(frozen=True)
class BriefingTick:
    seconds_left: int


@dataclass(frozen=True)
class ReadyCountChanged:
    count: int


@dataclass(frozen=True)
class BriefingEnded:
    pass


@dataclass(frozen=True)
class CodingTick:
    coding_seconds_left: int
    turn_seconds_left: int


@dataclass(frozen=True)
class CodeEdited:
    code: str
    author: str


@dataclass(frozen=True)
class TurnPassed:
    current_player: str
    code: str
    chat: Chat


@dataclass(frozen=True)
class ChatChanged:
    chat: Chat


@dataclass(frozen=True)
class CodingEnded:
    reason: Literal["solved", "timeout"]
    solved_by: Optional[str]
    commits: tuple[CommitEntry, ...]
    votes: dict[str, int]
    chat: Chat


@dataclass(frozen=True)
class VotesChanged:
    votes: dict[str, int]
    chat: Chat


@dataclass(frozen=True)
class VotingTick:
    seconds_left: int


@dataclass(frozen=True)
class VotingEnded:
    voted: tuple[str, ...]
    imposter: str


@dataclass(frozen=True)
class PlayersChanged:
    players: tuple[str, ...]
    current_player: str
    chat: Chat


@dataclass(frozen=True)
class GameAborted:
    reason: Literal["imposter-disconnected", "not-enough-players"]


Event = Union[
    GameBegan, BriefingTick, ReadyCountChanged, BriefingEnded, CodingTick, CodeEdited,
    TurnPassed, ChatChanged, CodingEnded, VotesChanged, VotingTick, VotingEnded,
    PlayersChanged, GameAborted,
]
