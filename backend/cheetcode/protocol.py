"""Every message on the wire, in both directions.

Wire names are camelCase (`roomId`), Python names are snake_case (`room_id`);
the alias generator maps between them. Inbound models ignore unknown fields, so
clients that still send `playerId` everywhere keep working: identity comes from
the connection, never from the message.
"""
import json
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from pydantic.alias_generators import to_camel

from cheetcode.problems import TestCase

MAX_CODE_LENGTH = 20_000
MAX_CHAT_LENGTH = 500
MAX_ID_LENGTH = 64

Id = Annotated[str, Field(max_length=MAX_ID_LENGTH)]
Code = Annotated[str, Field(max_length=MAX_CODE_LENGTH)]
# The frontend sends a preformatted display time ("10:42 AM"); system messages use epoch seconds.
Timestamp = Union[Annotated[str, Field(max_length=32)], float]


# --- Client → server

class _Inbound(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True,
                              extra="ignore", frozen=True)


class CreateRoom(_Inbound):
    type: Literal["create-room"]
    player_id: Id


class JoinRoom(_Inbound):
    type: Literal["join-room"]
    room_id: Id
    player_id: Id


class LeaveRoom(_Inbound):
    type: Literal["leave-room"]


class StartGame(_Inbound):
    type: Literal["start-game"]


class SetReady(_Inbound):
    type: Literal["set-ready"]


class NewCode(_Inbound):
    type: Literal["new-code"]
    code: Code


class RunTests(_Inbound):
    type: Literal["run-test-cycle"]
    # Ignored: tests run against the server's copy of the shared code.
    code: Optional[str] = None


class SendMessage(_Inbound):
    type: Literal["send-message"]
    message: Annotated[str, Field(min_length=1, max_length=MAX_CHAT_LENGTH)]
    timestamp: Timestamp = ""


class CastVote(_Inbound):
    type: Literal["cast-vote"]
    voted_id: Id


InboundMessage = Annotated[
    Union[CreateRoom, JoinRoom, LeaveRoom, StartGame, SetReady, NewCode, RunTests,
          SendMessage, CastVote],
    Field(discriminator="type"),
]
_inbound_adapter: TypeAdapter[InboundMessage] = TypeAdapter(InboundMessage)


class ProtocolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse_inbound(raw: Union[str, bytes]) -> InboundMessage:
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ProtocolError("invalid-json", "Invalid JSON") from None
    if not isinstance(data, dict):
        raise ProtocolError("invalid-message", "Message must be a JSON object")
    try:
        return _inbound_adapter.validate_python(data)
    except ValidationError as e:
        first = e.errors()[0]
        if first["type"] == "union_tag_not_found":
            raise ProtocolError("missing-type", "Missing message type") from None
        if first["type"] == "union_tag_invalid":
            raise ProtocolError("unknown-type", f"Unknown message type: {data['type']}") from None
        field = ".".join(str(part) for part in first["loc"][1:])
        raise ProtocolError("invalid-message", f"Invalid field '{field}': {first['msg']}") from None


# --- Server → client

class ChatMessage(BaseModel):
    sender: str
    message: str
    timestamp: Timestamp


class Commit(BaseModel):
    player_id: str  # snake_case on the wire, as the frontend expects
    code: str


class ProblemView(BaseModel):
    """What crewmates see."""
    id: int
    title: str
    difficulty: str
    description: str
    examples: list[str]
    constraints: list[str]
    topics: list[str]
    code: str


class ImposterBrief(BaseModel):
    """What the imposter sees: topic hints and the starter code, nothing else."""
    topics: list[str]
    code: str


class Outbound(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    def to_json(self) -> str:
        return self.model_dump_json(by_alias=True, exclude_none=True)


class RoomCreated(Outbound):
    type: Literal["room-created"] = "room-created"
    room_id: str
    player_id: str
    min_players: int
    max_players: int


class RoomJoined(Outbound):
    type: Literal["room-joined"] = "room-joined"
    room_id: str
    player_id: str
    player_list: list[str]
    min_players: int
    max_players: int


class UnableToJoin(Outbound):
    type: Literal["unable-to-join"] = "unable-to-join"
    error_message: str


class RoomPlayersUpdate(Outbound):
    type: Literal["room-players-update"] = "room-players-update"
    player_list: list[str]


class GameStarted(Outbound):
    type: Literal["game-started"] = "game-started"
    player_list: list[str]
    # Only the imposter is told, and only about themselves.
    imposter_id: Optional[str] = None
    chat: list[ChatMessage]
    problem: Union[ProblemView, ImposterBrief]
    test_cycle: list[TestCase]  # empty for the imposter
    turn_seconds: int
    voting_seconds: int


class BriefingTimeLeft(Outbound):
    type: Literal["briefing-time-left"] = "briefing-time-left"
    briefing_time_left: int


class PlayerReady(Outbound):
    type: Literal["player-ready"] = "player-ready"
    ready_count: int


class BriefingOver(Outbound):
    type: Literal["briefing-over"] = "briefing-over"


class CodingTimeLeft(Outbound):
    type: Literal["coding-time-left"] = "coding-time-left"
    coding_time_left: int
    turn_time_left: int


class NewCodeBroadcast(Outbound):
    type: Literal["new-code"] = "new-code"
    code: str


class NextTurn(Outbound):
    type: Literal["next-turn"] = "next-turn"
    current_player: str
    code: str
    chat: list[ChatMessage]


class ChatUpdate(Outbound):
    type: Literal["chat-update"] = "chat-update"
    chat: list[ChatMessage]


class TestResults(Outbound):
    __test__ = False  # not a pytest test class

    type: Literal["test-results"] = "test-results"
    error: bool
    time_limit_exceeded: bool
    output_list: list[Any]
    passed_list: list[bool]


class CodingOver(Outbound):
    type: Literal["coding-over"] = "coding-over"
    reason: Literal["solved", "timeout"]
    solved_by: Optional[str] = None
    commits: list[Commit]
    votes: dict[str, int]
    chat: list[ChatMessage]


class VoteCasted(Outbound):
    type: Literal["vote-casted"] = "vote-casted"
    vote_list: dict[str, int]
    chat: list[ChatMessage]


class VotingTimeLeft(Outbound):
    type: Literal["voting-time-left"] = "voting-time-left"
    voting_time_left: int


class VotingOver(Outbound):
    type: Literal["voting-over"] = "voting-over"
    voted: list[str]
    voted_correctly: bool
    imposter_id: str


class GamePlayersUpdate(Outbound):
    type: Literal["game-players-update"] = "game-players-update"
    player_list: list[str]
    current_player: str
    chat: list[ChatMessage]


class ImposterDisconnected(Outbound):
    type: Literal["imposter-disconnected"] = "imposter-disconnected"


class NotEnoughPlayers(Outbound):
    type: Literal["not-enough-players"] = "not-enough-players"


class ServerError(Outbound):
    type: Literal["error"] = "error"
    code: str
    message: str


OutboundMessage = Union[
    RoomCreated, RoomJoined, UnableToJoin, RoomPlayersUpdate, GameStarted, BriefingTimeLeft,
    PlayerReady, BriefingOver, CodingTimeLeft, NewCodeBroadcast, NextTurn, ChatUpdate,
    TestResults, CodingOver, VoteCasted, VotingTimeLeft, VotingOver, GamePlayersUpdate,
    ImposterDisconnected, NotEnoughPlayers, ServerError,
]
