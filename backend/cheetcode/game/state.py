"""The game rules as a synchronous state machine: no sockets, no asyncio, no sleeping.

Every public method either raises GameError (the action is not allowed) or
applies the action and returns the events it caused. Time advances only through
tick(), which the room calls once per second.
"""
import random
from collections.abc import Sequence
from enum import Enum
from typing import Callable, Literal, Optional, Union

from cheetcode.config import Settings
from cheetcode.game.events import (
    BriefingEnded,
    BriefingTick,
    Chat,
    ChatChanged,
    ChatEntry,
    CodeEdited,
    CodingEnded,
    CodingTick,
    CommitEntry,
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

SYSTEM = "System"


class Phase(str, Enum):
    BRIEFING = "briefing"
    CODING = "coding"
    VOTING = "voting"
    RESULTS = "results"
    ABORTED = "aborted"


class GameError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class Game:
    def __init__(
        self,
        player_ids: Sequence[str],
        problem: Problem,
        settings: Settings,
        rng: random.Random,
        clock: Callable[[], float],
    ):
        if len(player_ids) < settings.min_players:
            raise GameError("not-enough-players",
                            f"Need at least {settings.min_players} players to start")
        self._settings = settings
        self._clock = clock

        self.players: list[str] = list(player_ids)  # turn order
        rng.shuffle(self.players)
        self.imposter: str = rng.choice(self.players)
        self.problem = problem

        self.phase = Phase.BRIEFING
        self.current_index = 0
        self.code = problem.code
        self.ready: set[str] = set()
        self.votes: dict[str, str] = {}  # voter -> target
        self.chat: list[ChatEntry] = []
        self.commits: list[CommitEntry] = [CommitEntry(SYSTEM, problem.code)]

        self._briefing_left = settings.briefing_seconds
        self._coding_left = settings.coding_seconds
        self._turn_left = settings.turn_seconds
        self._voting_left = settings.voting_seconds

        self._announce("Chatroom is open. Keep your clues subtle.")

    # --- Queries

    @property
    def current_player(self) -> str:
        return self.players[self.current_index]

    @property
    def is_over(self) -> bool:
        return self.phase in (Phase.RESULTS, Phase.ABORTED)

    def tally(self) -> dict[str, int]:
        counts = {p: 0 for p in self.players}
        for target in self.votes.values():
            if target in counts:
                counts[target] += 1
        return counts

    def voted_out(self) -> list[str]:
        counts = self.tally()
        top = max(counts.values(), default=0)
        return [] if top == 0 else [p for p in self.players if counts[p] == top]

    # --- Commands

    def begin(self) -> list[Event]:
        return [GameBegan(tuple(self.players), self.imposter, self.problem, self._chat(),
                          self._settings.turn_seconds, self._settings.voting_seconds)]

    def tick(self) -> list[Event]:
        """Advance the clock by one second."""
        if self.phase is Phase.BRIEFING:
            if self._briefing_left <= 0:
                return self._end_briefing()
            self._briefing_left -= 1
            return [BriefingTick(self._briefing_left + 1)]
        if self.phase is Phase.CODING:
            if self._turn_left <= 0 or self._coding_left <= 0:
                return self._end_turn()
            return self._coding_tick()
        if self.phase is Phase.VOTING:
            if self._voting_left <= 0:
                return self._end_voting()
            return self._voting_tick()
        return []

    def set_ready(self, player: str) -> list[Event]:
        self._require_player(player)
        self._require_phase(Phase.BRIEFING, "Not in briefing phase")
        self.ready.add(player)
        events: list[Event] = [ReadyCountChanged(len(self.ready))]
        if self._everyone_ready():
            events += self._end_briefing()
        return events

    def edit_code(self, player: str, code: str) -> list[Event]:
        self._require_turn(player)
        if code == self.code:
            return []
        self.code = code
        return [CodeEdited(code, player)]

    def code_for_test_run(self, player: str) -> str:
        """Check that `player` may run tests now and return the code to test."""
        self._require_turn(player)
        return self.code

    def submit_solution(self, player: str, code: str) -> list[Event]:
        """Record a run that passed every test. Ignored if coding already ended."""
        if self.phase is not Phase.CODING:
            return []
        self.commits.append(CommitEntry(player, code))
        return self._begin_voting("solved", solved_by=player)

    def send_chat(self, player: str, message: str, timestamp: Union[str, float]) -> list[Event]:
        self._require_player(player)
        self.chat.append(ChatEntry(player, message, timestamp))
        return [ChatChanged(self._chat())]

    def cast_vote(self, voter: str, target: str) -> list[Event]:
        self._require_player(voter)
        self._require_phase(Phase.VOTING, "Voting not in progress")
        if target not in self.players:
            raise GameError("unknown-player", f"No player named {target}")
        if target == voter:
            raise GameError("invalid-vote", "You cannot vote for yourself")
        if voter in self.votes:
            raise GameError("already-voted", "You have already voted")

        self.votes[voter] = target
        self._announce(f"{voter} has cast their vote.")
        events: list[Event] = [VotesChanged(self.tally(), self._chat())]
        if self._everyone_voted():
            events += self._end_voting()
        return events

    def remove_player(self, player: str) -> list[Event]:
        if player not in self.players:
            return []
        index = self.players.index(player)
        was_current = index == self.current_index
        self.players.pop(index)
        self.ready.discard(player)
        if index < self.current_index:
            self.current_index -= 1
        elif self.current_index >= len(self.players):
            self.current_index = 0

        if self.is_over:
            return []
        if player == self.imposter:
            self.phase = Phase.ABORTED
            return [GameAborted("imposter-disconnected")]
        if len(self.players) < self._settings.min_players:
            self.phase = Phase.ABORTED
            return [GameAborted("not-enough-players")]

        self._announce(f"{player} disconnected.")
        if self.phase is Phase.CODING and was_current:
            self._announce(f"{self.current_player}'s turn to code.")
        events: list[Event] = [PlayersChanged(tuple(self.players), self.current_player, self._chat())]

        if self.phase is Phase.BRIEFING and self._everyone_ready():
            events += self._end_briefing()
        elif self.phase is Phase.VOTING and self._everyone_voted():
            events += self._end_voting()
        return events

    # --- Phase transitions

    def _end_briefing(self) -> list[Event]:
        self.phase = Phase.CODING
        return [BriefingEnded(), *self._coding_tick()]

    def _coding_tick(self) -> list[Event]:
        event = CodingTick(self._coding_left, self._turn_left)
        self._coding_left -= 1
        self._turn_left -= 1
        return [event]

    def _end_turn(self) -> list[Event]:
        self.commits.append(CommitEntry(self.current_player, self.code))
        if self._coding_left <= 0:
            return self._begin_voting("timeout", solved_by=None)
        self.current_index = (self.current_index + 1) % len(self.players)
        self._turn_left = self._settings.turn_seconds
        self._announce(f"{self.current_player}'s turn to code.")
        return [TurnPassed(self.current_player, self.code, self._chat()), *self._coding_tick()]

    def _begin_voting(self, reason: Literal["solved", "timeout"],
                      solved_by: Optional[str]) -> list[Event]:
        self.phase = Phase.VOTING
        self._announce("Voting has begun. Vote for the imposter!")
        ended = CodingEnded(reason, solved_by, tuple(self.commits), self.tally(), self._chat())
        return [ended, *self._voting_tick()]

    def _voting_tick(self) -> list[Event]:
        self._voting_left -= 1
        return [VotingTick(self._voting_left + 1)]

    def _end_voting(self) -> list[Event]:
        self.phase = Phase.RESULTS
        return [VotingEnded(tuple(self.voted_out()), self.imposter)]

    # --- Helpers

    def _everyone_ready(self) -> bool:
        return set(self.players) <= self.ready

    def _everyone_voted(self) -> bool:
        return all(p in self.votes for p in self.players)

    def _announce(self, message: str) -> None:
        self.chat.append(ChatEntry(SYSTEM, message, self._clock()))

    def _chat(self) -> Chat:
        return tuple(self.chat)

    def _require_player(self, player: str) -> None:
        if player not in self.players:
            raise GameError("not-in-game", "You are not in this game")

    def _require_phase(self, phase: Phase, message: str) -> None:
        if self.phase is not phase:
            raise GameError("wrong-phase", message)

    def _require_turn(self, player: str) -> None:
        self._require_player(player)
        self._require_phase(Phase.CODING, "Coding not in progress")
        if player != self.current_player:
            raise GameError("not-your-turn", "It is not your turn")
